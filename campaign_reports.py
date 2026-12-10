#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""گزارش مدیریتی کمپین‌ها با خروجی Excel و HTML آماده چاپ به PDF."""
from __future__ import annotations

import argparse
import html
import sqlite3
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from campaign_engine import DEFAULT_DB, EVENT_TYPES, VALID_CONSENT, connect, refresh_scheduled_statuses

DEFAULT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DEFAULT_LISTINGS_DB = DEFAULT_ROOT / "data" / "amlak.sqlite3"
EVENT_LABELS = {**EVENT_TYPES, "lead": "ثبت سرنخ", "qualified": "سرنخ معتبر"}


def _date_bound(value: str | None, label: str) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{label} bayad YYYY-MM-DD bashad.") from exc


def _listing_count(path: str | Path) -> int:
    db = Path(path)
    if not db.exists():
        return 0
    con = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True, timeout=5)
    try:
        exists = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='listings'"
        ).fetchone()
        return int(con.execute("SELECT COUNT(*) FROM listings").fetchone()[0]) if exists else 0
    finally:
        con.close()


def build_report(
    db_path: str | Path = DEFAULT_DB,
    listings_db: str | Path = DEFAULT_LISTINGS_DB,
    *,
    period: str = "daily",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    if period not in {"daily", "monthly"}:
        raise ValueError("period bayad daily ya monthly bashad.")
    start, end = _date_bound(start, "tarikhe shoroo"), _date_bound(end, "tarikhe payan")
    if start and end and end < start:
        raise ValueError("tarikhe payan nemitavanad ghabl az tarikhe shoroo bashad.")

    con = connect(db_path)
    try:
        refresh_scheduled_statuses(con)
        campaigns = [dict(row) for row in con.execute(
            "SELECT id,name,city,category,status,budget,actual_cost,goal,target_audience,starts_at,ends_at FROM campaigns ORDER BY id"
        )]
        where, params = [], []
        if start:
            where.append("date(created_at) >= date(?)")
            params.append(start)
        if end:
            where.append("date(created_at) <= date(?)")
            params.append(end)
        lead_sql = "SELECT id,campaign_id,consent_status,stage,created_at FROM leads"
        if where:
            lead_sql += " WHERE " + " AND ".join(where)
        leads = [dict(row) for row in con.execute(lead_sql, params)]

        event_where, event_params = [], []
        if start:
            event_where.append("date(occurred_at) >= date(?)")
            event_params.append(start)
        if end:
            event_where.append("date(occurred_at) <= date(?)")
            event_params.append(end)
        event_sql = "SELECT id,campaign_id,lead_id,event_type,details,occurred_at FROM campaign_events"
        if event_where:
            event_sql += " WHERE " + " AND ".join(event_where)
        events = [dict(row) for row in con.execute(event_sql, event_params)]
    finally:
        con.close()

    campaign_map = {row["id"]: row for row in campaigns}
    leads_by_campaign: dict[int, list[dict]] = defaultdict(list)
    events_by_campaign: dict[int, list[dict]] = defaultdict(list)
    for row in leads:
        if row["campaign_id"] in campaign_map:
            leads_by_campaign[row["campaign_id"]].append(row)
    for row in events:
        if row["campaign_id"] in campaign_map:
            events_by_campaign[row["campaign_id"]].append(row)

    campaign_rows = []
    for campaign in campaigns:
        cid = campaign["id"]
        c_leads = leads_by_campaign[cid]
        c_events = events_by_campaign[cid]
        total = len(c_leads)
        qualified = sum(x["consent_status"] in VALID_CONSENT for x in c_leads)
        customers = sum(x["stage"] == "مشتری" for x in c_leads)
        followups = sum(x["event_type"] == "follow_up" for x in c_events)
        conversions = max(sum(x["event_type"] == "conversion" for x in c_events), customers)
        campaign_rows.append({
            "id": cid, "name": campaign["name"], "city": campaign["city"],
            "category": campaign["category"], "status": campaign["status"],
            "budget": float(campaign["budget"] or 0),
            "actual_cost": float(campaign["actual_cost"] or 0),
            "goal": campaign["goal"], "audience": campaign["target_audience"],
            "leads": total, "qualified": qualified, "customers": customers,
            "followups": followups, "conversions": conversions,
            "qualified_rate": round(qualified * 100 / total, 2) if total else 0,
            "conversion_rate": round(conversions * 100 / qualified, 2) if qualified else 0,
            "cost_per_lead": round(float(campaign["actual_cost"] or 0) / total, 2) if total else 0,
        })

    total_leads = len(leads)
    qualified_total = sum(x["consent_status"] in VALID_CONSENT for x in leads)
    customers_total = sum(x["stage"] == "مشتری" for x in leads)
    followups_total = sum(x["event_type"] == "follow_up" for x in events)
    conversions_total = sum(x["conversions"] for x in campaign_rows)

    timeline: dict[str, dict[str, int]] = defaultdict(
        lambda: {"leads": 0, "qualified": 0, "customers": 0, "followups": 0, "conversions": 0}
    )
    def bucket(timestamp: str | None) -> str:
        value = (timestamp or "")[:10]
        if not value:
            return "نامشخص"
        return value[:7] if period == "monthly" else value

    for lead in leads:
        key = bucket(lead["created_at"])
        timeline[key]["leads"] += 1
        if lead["consent_status"] in VALID_CONSENT:
            timeline[key]["qualified"] += 1
        if lead["stage"] == "مشتری":
            timeline[key]["customers"] += 1
    for event in events:
        key = bucket(event["occurred_at"])
        if event["event_type"] == "follow_up":
            timeline[key]["followups"] += 1
        elif event["event_type"] == "conversion":
            timeline[key]["conversions"] += 1

    variant_counts: dict[tuple[int, str], int] = defaultdict(int)
    for event in events:
        if event["event_type"] == "variant":
            variant_counts[(event["campaign_id"], event["details"] or "بدون نام")] += 1

    summary = {
        "ads": _listing_count(listings_db),
        "campaigns": len(campaigns),
        "leads": total_leads,
        "qualified_leads": qualified_total,
        "new_customers": customers_total,
        "followups": followups_total,
        "conversions": conversions_total,
        "conversion_rate": round(conversions_total * 100 / qualified_total, 2) if qualified_total else 0,
        "qualified_rate": round(qualified_total * 100 / total_leads, 2) if total_leads else 0,
        "planned_budget": sum(float(x["budget"] or 0) for x in campaigns),
        "actual_cost": sum(float(x["actual_cost"] or 0) for x in campaigns),
    }
    variants = [
        {"campaign_id": cid, "campaign": campaign_map[cid]["name"], "variant": name, "selections": count}
        for (cid, name), count in sorted(variant_counts.items())
    ]
    return {
        "summary": summary,
        "campaigns": campaign_rows,
        "timeline": [{"period": key, **timeline[key]} for key in sorted(timeline)],
        "variants": variants,
        "events": events,
        "period": period,
        "start": start,
        "end": end,
    }


def write_excel(report: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    summary = wb.active
    summary.title = "خلاصه"
    summary.sheet_view.rightToLeft = True
    labels = [
        ("آگهی‌های استخراج‌شده", "ads"), ("تعداد کمپین‌ها", "campaigns"),
        ("کل سرنخ‌ها", "leads"), ("سرنخ معتبر", "qualified_leads"),
        ("مشتری جدید", "new_customers"), ("پیگیری‌ها", "followups"),
        ("تبدیل ثبت‌شده", "conversions"), ("نرخ تبدیل درصد", "conversion_rate"),
        ("نرخ اعتبار سرنخ درصد", "qualified_rate"), ("بودجه برنامه‌ریزی‌شده", "planned_budget"),
        ("هزینه ثبت‌شده", "actual_cost"),
    ]
    summary.append(["شاخص", "مقدار"])
    for label, key in labels:
        summary.append([label, report["summary"][key]])

    campaigns = wb.create_sheet("کمپین‌ها")
    campaigns.sheet_view.rightToLeft = True
    camp_headers = ["شناسه", "نام", "شهر", "حوزه", "وضعیت", "بودجه", "هزینه", "هدف", "مخاطب", "سرنخ", "معتبر", "مشتری", "پیگیری", "تبدیل", "نرخ تبدیل٪", "هزینه هر سرنخ"]
    campaigns.append(camp_headers)
    for x in report["campaigns"]:
        campaigns.append([x["id"], x["name"], x["city"], x["category"], x["status"], x["budget"], x["actual_cost"], x["goal"], x["audience"], x["leads"], x["qualified"], x["customers"], x["followups"], x["conversions"], x["conversion_rate"], x["cost_per_lead"]])

    timeline = wb.create_sheet("روند")
    timeline.sheet_view.rightToLeft = True
    timeline.append(["بازه", "سرنخ", "معتبر", "مشتری", "پیگیری", "تبدیل"])
    for x in report["timeline"]:
        timeline.append([x["period"], x["leads"], x["qualified"], x["customers"], x["followups"], x["conversions"]])

    variants = wb.create_sheet("نسخه پیام")
    variants.sheet_view.rightToLeft = True
    variants.append(["شناسه کمپین", "کمپین", "نسخه پیام", "تعداد ثبت انتخاب"])
    for x in report["variants"]:
        variants.append([x["campaign_id"], x["campaign"], x["variant"], x["selections"]])

    events = wb.create_sheet("رویدادها")
    events.sheet_view.rightToLeft = True
    events.append(["شناسه", "کمپین", "سرنخ", "نوع رویداد", "جزئیات", "زمان"])
    names = {x["id"]: x["name"] for x in report["campaigns"]}
    for x in report["events"]:
        events.append([x["id"], names.get(x["campaign_id"], ""), x["lead_id"], EVENT_LABELS.get(x["event_type"], x["event_type"]), x["details"], x["occurred_at"]])

    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(name="Tahoma", bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="164E63")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for column in ws.columns:
            letter = get_column_letter(column[0].column)
            width = min(42, max(12, max(len(str(cell.value or "")) for cell in column) + 2))
            ws.column_dimensions[letter].width = width
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(horizontal="right", vertical="center")
    wb.save(path)
    return path


def write_html(report: dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    summary_labels = [
        ("آگهی استخراج‌شده", "ads"), ("کمپین", "campaigns"),
        ("سرنخ", "leads"), ("سرنخ معتبر", "qualified_leads"),
        ("مشتری جدید", "new_customers"), ("پیگیری", "followups"),
        ("نرخ تبدیل", "conversion_rate"),
    ]
    cards = "".join(
        f'<article><small>{html.escape(label)}</small><strong>{report["summary"][key]:,}{"٪" if key == "conversion_rate" else ""}</strong></article>'
        for label, key in summary_labels
    )
    campaign_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value if value is not None else ''))}</td>" for value in [
            x["name"], x["city"], x["category"], x["status"], x["leads"],
            x["qualified"], x["customers"], x["followups"], x["conversion_rate"],
            f'{x["actual_cost"]:,.0f}',
        ]) + "</tr>" for x in report["campaigns"]
    ) or '<tr><td colspan="10">کمپینی ثبت نشده است.</td></tr>'
    timeline_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in [
            x["period"], x["leads"], x["qualified"], x["customers"], x["followups"], x["conversions"]
        ]) + "</tr>" for x in report["timeline"]
    ) or '<tr><td colspan="6">داده‌ای برای بازه انتخاب‌شده وجود ندارد.</td></tr>'
    max_leads = max([x["leads"] for x in report["timeline"]] or [1]) or 1
    bars = "".join(
        f'<div class="bar-row"><span>{html.escape(x["period"])}</span><div><i style="width:{x["leads"] * 100 / max_leads:.1f}%"></i></div><b>{x["leads"]}</b></div>'
        for x in report["timeline"]
    )
    variant_rows = "".join(
        f'<tr><td>{html.escape(x["campaign"])}</td><td>{html.escape(x["variant"])}</td><td>{x["selections"]}</td></tr>'
        for x in report["variants"]
    ) or '<tr><td colspan="3">هنوز رویداد انتخاب نسخه پیام ثبت نشده است.</td></tr>'
    period_label = "روزانه" if report["period"] == "daily" else "ماهانه"
    range_label = f'{report["start"] or "ابتدای داده‌ها"} تا {report["end"] or "امروز"}'
    document = f"""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>گزارش کمپین‌ها</title><style>
*{{box-sizing:border-box}}body{{font-family:Tahoma,Arial,sans-serif;background:#f4f6f8;color:#18212b;margin:0;padding:18px}}
main{{max-width:1100px;margin:auto}}header{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}}
button{{border:0;border-radius:8px;padding:10px 16px;background:#164e63;color:#fff;font-size:14px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:18px 0}}
article,section{{background:#fff;border-radius:12px;padding:14px;margin:12px 0;box-shadow:0 1px 5px #0001}}
article small{{display:block;color:#64748b}}article strong{{display:block;font-size:22px;margin-top:8px}}
table{{width:100%;border-collapse:collapse;min-width:720px}}th,td{{padding:10px;border-bottom:1px solid #e5eaf0;text-align:right;font-size:13px}}th{{background:#edf2f6}}
.scroll{{overflow:auto}}.bar-row{{display:grid;grid-template-columns:110px 1fr 40px;gap:10px;align-items:center;margin:8px 0;font-size:12px}}
.bar-row div{{height:12px;background:#e8eef3;border-radius:8px;overflow:hidden}}.bar-row i{{display:block;height:100%;background:#167c80;border-radius:8px}}
.note{{color:#64748b;font-size:12px}}@media print{{body{{background:#fff;padding:0}}button{{display:none}}article,section{{box-shadow:none;break-inside:avoid}}}}
</style><main><header><div><h1>گزارش مدیریتی کمپین‌ها</h1><p class="note">بازه: {html.escape(range_label)} | تجمیع: {period_label}</p></div><button onclick="window.print()">چاپ / ذخیره PDF</button></header>
<div class="cards">{cards}</div>
<section><h2>عملکرد کمپین‌ها</h2><div class="scroll"><table><thead><tr><th>کمپین</th><th>شهر</th><th>حوزه</th><th>وضعیت</th><th>سرنخ</th><th>معتبر</th><th>مشتری</th><th>پیگیری</th><th>نرخ تبدیل٪</th><th>هزینه</th></tr></thead><tbody>{campaign_rows}</tbody></table></div></section>
<section><h2>روند {period_label} سرنخ‌ها</h2>{bars or '<p>داده‌ای موجود نیست.</p>'}</section>
<section><h2>جدول روند</h2><div class="scroll"><table><thead><tr><th>بازه</th><th>سرنخ</th><th>معتبر</th><th>مشتری</th><th>پیگیری</th><th>تبدیل</th></tr></thead><tbody>{timeline_rows}</tbody></table></div></section>
<section><h2>مقایسه نسخه‌های پیام</h2><p class="note">این بخش تعداد ثبت رویداد انتخاب/استفاده نسخه را نشان می‌دهد؛ به‌تنهایی معیار اثربخشی یا نرخ پاسخ نیست.</p><div class="scroll"><table><thead><tr><th>کمپین</th><th>نسخه</th><th>تعداد رویداد</th></tr></thead><tbody>{variant_rows}</tbody></table></div></section>
<p class="note">نرخ تبدیل = تعداد تبدیل ثبت‌شده تقسیم بر سرنخ‌های معتبر. سرنخ معتبر فقط با رضایت ثبت‌شده یا درخواست تماس محاسبه می‌شود. هیچ پیام خودکاری از این گزارش ارسال نمی‌شود.</p></main></html>"""
    path.write_text(document, encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="gozareshe roozane/mahane campaign ha")
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--listings-db", default=str(DEFAULT_LISTINGS_DB))
    parser.add_argument("--period", choices=["daily", "monthly"], default="daily")
    parser.add_argument("--from", dest="start")
    parser.add_argument("--to", dest="end")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    report = build_report(
        args.db, args.listings_db, period=args.period, start=args.start, end=args.end
    )
    output = Path(args.output_dir)
    stamp = date.today().isoformat()
    excel_path = write_excel(report, output / f"campaign-report-{stamp}.xlsx")
    html_path = write_html(report, output / f"campaign-report-{stamp}.html")
    print(f"Excel: {excel_path}")
    print(f"HTML/PDF-ready: {html_path}")
    print(f"sarnakh: {report['summary']['leads']} | motabar: {report['summary']['qualified_leads']} | moshtari: {report['summary']['new_customers']} | nerkhe tabdil: {report['summary']['conversion_rate']}%")


if __name__ == "__main__":
    main()
