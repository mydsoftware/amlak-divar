#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""داشبورد سبک موبایل؛ بدون Streamlit و وابستگی به سرویس بیرونی."""
from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from dashboard_data import load_dashboard_data
from dashboard_insights import build_dashboard_insights
from property_map import build_map_html
from listing_monitor import list_alerts
from runtime_health import build_health_status


def build_html(db_path: str | Path) -> str:
    listings, snapshots = load_dashboard_data(db_path)
    priced = [x["price_per_meter"] for x in listings
              if x.get("price_per_meter") and x["price_per_meter"] > 0]
    median = statistics.median(priced) if priced else None
    insights = build_dashboard_insights(listings, snapshots)
    rows = []
    for item in listings[:500]:
        title = escape(str(item.get("title") or "بدون عنوان"))
        category = escape(str(item.get("category") or ""))
        district = escape(str(item.get("neighborhood") or ""))
        area = escape(str(item.get("area") or "—"))
        price = escape(str(item.get("total_price") or "—"))
        ppm = escape(str(item.get("price_per_meter") or "—"))
        url = str(item.get("url") or "")
        link = f'<a href="{escape(url, quote=True)}" rel="noopener">مشاهده</a>' if url.startswith("https://divar.ir/") else "—"
        rows.append(f"<tr><td>{title}</td><td>{category}</td><td>{district}</td><td>{area}</td><td>{price}</td><td>{ppm}</td><td>{link}</td></tr>")
    table = "".join(rows) or '<tr><td colspan="7">هنوز آگهی‌ای در بانک ثبت نشده است.</td></tr>'
    group_rows = "".join(
        f'<tr><td>{escape(str(x["category"]))}</td><td>{escape(str(x["neighborhood"]))}</td><td>{x["sample_size"]}</td><td>{x["median_price_per_meter"]:,}</td><td>{escape(x["confidence"])}</td></tr>'
        for x in insights["groups"][:30]
    ) or '<tr><td colspan="5">نمونه کافی برای تحلیل وجود ندارد.</td></tr>'
    opportunity_rows = "".join(
        f'<tr><td>{escape(x["title"])}</td><td>{escape(x["neighborhood"])}</td><td>{x["price_per_meter"]:,}</td><td>{x["reference_price_per_meter"]:,}</td><td>{x["discount_percent"]:.1f}٪</td><td><a href="{escape(x["url"], quote=True)}" rel="noopener">مشاهده</a></td></tr>'
        for x in insights["opportunities"][:30]
        if x["url"].startswith("https://divar.ir/")
    ) or '<tr><td colspan="6">فرصت تأییدشده‌ای با نمونه مرجع کافی پیدا نشد.</td></tr>'
    trend_rows = "".join(
        f'<tr><td>{escape(str(x["neighborhood"]))}</td><td>{escape(str(x["category"]))}</td><td>{x["change_percent"]:+.1f}٪</td><td>{escape(str(x["latest_date"]))}</td></tr>'
        for x in insights["trends"][:20]
    ) or '<tr><td colspan="4">برای محاسبه روند، حداقل دو snapshot لازم است.</td></tr>'
    median_text = f"{median:,.0f} تومان" if median is not None else "—"
    alert_count = len(list_alerts(db_path, 500))
    return f"""<!doctype html>
<html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>داشبورد املاک دزفول</title>
<style>
*{{box-sizing:border-box}}body{{font-family:Tahoma,Arial,sans-serif;background:#f4f6f8;color:#18212b;margin:0;padding:16px}}
main{{max-width:1100px;margin:auto}}h1{{font-size:22px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}
.card,section{{background:white;border-radius:12px;padding:14px;margin:12px 0;box-shadow:0 1px 5px #0001}}
.value{{font-size:21px;font-weight:bold;margin-top:8px}}.table-wrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;min-width:720px}}
th,td{{padding:10px;border-bottom:1px solid #e8edf1;text-align:right;font-size:13px}}th{{background:#edf2f6}}
a,button{{color:#0757a6}}.actions{{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}}
.note{{color:#5d6874;font-size:12px}}
</style><main><h1>🏠 داشبورد بازار املاک دزفول</h1>
<p class="note">اطلاعات از پایگاه SQLite محلی خوانده می‌شود؛ قیمت‌ها پیشنهادی آگهی‌ها هستند.</p>
<div class="cards">
<div class="card">تعداد آگهی<div class="value">{len(listings):,}</div></div>
<div class="card">دارای قیمت متری<div class="value">{len(priced):,}</div></div>
<div class="card">میانه قیمت هر متر<div class="value">{escape(median_text)}</div></div>
<div class="card">تعداد snapshot<div class="value">{len(snapshots):,}</div></div>
</div>
<div class="actions"><a href="/map">نقشه هوشمند املاک</a><a href="/alerts">هشدارها ({alert_count})</a><a href="/export.csv">دریافت خروجی CSV</a><a href="/health">وضعیت سلامت سامانه</a><a href="/">بازخوانی صفحه</a></div>
<section><h2>تحلیل بازار به تفکیک محله</h2><div class="table-wrap"><table><thead><tr><th>نوع ملک</th><th>محله</th><th>نمونه</th><th>میانه هر متر (تومان)</th><th>اعتبار نمونه</th></tr></thead><tbody>{group_rows}</tbody></table></div></section>
<section><h2>فرصت‌های قیمتی نیازمند بررسی</h2><p class="note">مقایسه قیمت پیشنهادی آگهی با میانه نمونه مرجع؛ به معنی قطعی بودن زیرقیمت نیست.</p><div class="table-wrap"><table><thead><tr><th>ملک</th><th>محله</th><th>قیمت متری</th><th>مرجع متری</th><th>اختلاف</th><th>لینک</th></tr></thead><tbody>{opportunity_rows}</tbody></table></div></section>
<section><h2>تغییرات تاریخی قیمت</h2><div class="table-wrap"><table><thead><tr><th>محله</th><th>نوع ملک</th><th>تغییر میانه</th><th>آخرین ثبت</th></tr></thead><tbody>{trend_rows}</tbody></table></div></section>
<section><h2>کیفیت داده‌ها</h2><p>فاقد قیمت متری: {insights["data_quality"]["missing_price_per_meter"]:,} | فاقد متراژ: {insights["data_quality"]["missing_area"]:,} | محله نامشخص: {insights["data_quality"]["unknown_neighborhood"]:,}</p></section>
<section><h2>آخرین آگهی‌ها</h2><div class="table-wrap"><table><thead><tr><th>عنوان</th><th>دسته</th><th>محله</th><th>متراژ</th><th>قیمت کل</th><th>قیمت متری</th><th>لینک</th></tr></thead><tbody>{table}</tbody></table></div></section>
<p class="note">سرور فقط روی localhost اجرا می‌شود و به شبکه عمومی متصل نیست.</p></main></html>"""


def build_map_page(db_path: str | Path) -> str:
    listings, _ = load_dashboard_data(db_path)
    boundary_path = Path(__file__).resolve().parent / "data" / "neighborhoods_dezful.geojson"
    boundaries = None
    try:
        if boundary_path.exists():
            boundaries = json.loads(boundary_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        boundaries = None
    return build_map_html(listings, boundaries)


def build_alerts_html(db_path: str | Path) -> str:
    rows = list_alerts(db_path, 300)
    table = "".join(
        f'<tr><td>{escape(str(x["created_at"]))}</td><td>{escape("آگهی جدید" if x["alert_type"] == "new_listing" else ("تکراری احتمالی" if x["alert_type"] == "possible_duplicate" else "تغییر قیمت"))}</td><td>{escape(str(x["title"]))}</td><td>{escape(str(x["message"]))}</td><td>{escape(str(x["old_value"] if x["old_value"] is not None else "—"))}</td><td>{escape(str(x["new_value"] if x["new_value"] is not None else "—"))}</td><td><a href="https://divar.ir/v/{escape(str(x["token"]), quote=True)}" rel="noopener">مشاهده</a></td></tr>'
        for x in rows
    ) or '<tr><td colspan="7">هنوز هشداری ثبت نشده است.</td></tr>'
    return f"""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>هشدارهای املاک</title>
<style>body{{font-family:Tahoma,Arial;background:#f4f6f8;padding:16px;color:#18212b}}main{{max-width:1100px;margin:auto;background:#fff;padding:16px;border-radius:12px}}.wrap{{overflow:auto}}table{{border-collapse:collapse;width:100%;min-width:760px}}td,th{{padding:10px;border-bottom:1px solid #ddd;text-align:right;font-size:13px}}a{{color:#0757a6}}</style>
<main><h1>هشدارهای پایش آگهی‌ها</h1><p>هشدارها پس از اجرای چرخه پایش ثبت می‌شوند.</p><p><a href="/">بازگشت به داشبورد</a> | <a href="/map">نقشه املاک</a> | <a href="/health">وضعیت سلامت سامانه</a></p>
<div class="wrap"><table><thead><tr><th>زمان</th><th>نوع</th><th>عنوان</th><th>شرح</th><th>قیمت قبلی</th><th>قیمت جدید</th><th>آگهی</th></tr></thead><tbody>{table}</tbody></table></div></main></html>"""


def build_csv(db_path: str | Path) -> bytes:
    listings, _ = load_dashboard_data(db_path)
    output = io.StringIO(newline="")
    fields = ["title", "category", "neighborhood", "area", "total_price",
              "price_per_meter", "seller_type", "published_at", "url"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(listings)
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def make_handler(db_path: str | Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/health":
                body = json.dumps(build_health_status(db_path), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
            elif path == "/":
                body = build_html(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif path == "/map":
                body = build_map_page(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif path == "/alerts":
                body = build_alerts_html(db_path).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif path == "/export.csv":
                body = build_csv(db_path)
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="dezful-listings.csv"')
            else:
                body = b"Not found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print("[mobile-dashboard]", fmt % args)

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Local mobile dashboard")
    parser.add_argument("--db", default="data/amlak.sqlite3")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost"}:
        parser.error("برای امنیت، داشبورد فقط روی localhost قابل اجراست.")
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.db))
    print(f"Dashboard faal ast: http://{args.host}:{args.port}")
    print("Baraye tavaqof Ctrl+C ra bezanid.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard motavaqef shod.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
