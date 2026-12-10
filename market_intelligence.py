#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تحلیل فرصت‌های قیمت و تطبیق نیاز خریدار بر پایه داده‌های محلی دیوار."""
from __future__ import annotations
import argparse, csv, json, sqlite3, statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB = Path("data/amlak.sqlite3")
OUT = Path("output")
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def number(value: Any):
    if value is None or value == "": return None
    try: return float(str(value).translate(DIGITS).replace(",", "").replace("٬", "").strip())
    except (TypeError, ValueError): return None

def load_listings(db_path=DEFAULT_DB):
    path = Path(db_path)
    if not path.exists(): return []
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=10)
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "listings" not in tables: return []
        rows = []
        for token, payload, saved_at in con.execute("SELECT token,payload,saved_at FROM listings ORDER BY id DESC"):
            try: raw = json.loads(payload)
            except (TypeError, ValueError, json.JSONDecodeError): continue
            if not isinstance(raw, dict): continue
            rows.append({
                "token": str(token or ""), "title": str(raw.get("عنوان") or "بدون عنوان"),
                "category": str(raw.get("دسته") or "نامشخص").strip(),
                "neighborhood": str(raw.get("محله_نقشه") or raw.get("محدوده_نقشه") or raw.get("محله") or "نامشخص").strip(),
                "area": number(raw.get("متراژ")), "total_price": number(raw.get("قیمت_کل")),
                "price_per_meter": number(raw.get("قیمت_هر_متر")), "rooms": number(raw.get("تعداد_اتاق")),
                "year": number(raw.get("سال_ساخت")), "seller_type": str(raw.get("نوع_آگهی_دهنده") or "نامشخص"),
                "published_at": str(raw.get("تاریخ انتشار") or ""), "saved_at": str(saved_at or ""),
                "url": str(raw.get("لینک") or (f"https://divar.ir/v/{token}" if token else "")),
                "description": str(raw.get("توضیحات") or ""),
                "approximate_location": str(raw.get("موقعیت_تقریبی") or ""),
            })
        return rows
    finally: con.close()

def _median(values): return float(statistics.median(values)) if values else None

def analyze_opportunities(rows, min_samples=5, discount_threshold=10.0):
    if min_samples < 2: raise ValueError("hadaghal nemone bayad 2 bashad.")
    if not 0 <= discount_threshold <= 80: raise ValueError("astane takhfif bayad beyn 0 ta 80 bashad.")
    local, category = {}, {}
    for r in rows:
        p = r["price_per_meter"]
        if p is None or p <= 0: continue
        local.setdefault((r["category"], r["neighborhood"]), []).append(p)
        category.setdefault(r["category"], []).append(p)
    local = {k:_median(v) for k,v in local.items() if len(v)>=min_samples}
    category = {k:_median(v) for k,v in category.items() if len(v)>=min_samples}
    found, insufficient = [], 0
    for r in rows:
        p = r["price_per_meter"]
        if p is None or p <= 0: continue
        ref = local.get((r["category"],r["neighborhood"]))
        ref_type, confidence = "محله و دسته", "متوسط"
        if ref is None:
            ref = category.get(r["category"])
            ref_type, confidence = "کل دسته", "محدود"
        if ref is None or ref <= 0:
            insufficient += 1; continue
        discount = (ref-p)/ref*100
        if discount < discount_threshold: continue
        score = min(100, max(0, round(discount*2.2)) + (5 if r["area"] else 0) + (5 if r["total_price"] else 0))
        found.append({**r,"reference_price_per_meter":round(ref),"discount_percent":round(discount,2),
                      "reference_type":ref_type,"confidence":confidence,"opportunity_score":score,
                      "analysis_note":"قیمت پیشنهادی از میانه نمونه مرجع کمتر است؛ وضعیت بنا، سند، امکانات و موقعیت باید بررسی شوند."})
    found.sort(key=lambda x:(-x["opportunity_score"],-x["discount_percent"]))
    return {"generated_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "listing_count":len(rows),"eligible_count":sum(1 for r in rows if r["price_per_meter"] and r["price_per_meter"]>0),
            "opportunity_count":len(found),"insufficient_reference_count":insufficient,
            "min_samples":min_samples,"discount_threshold_percent":discount_threshold,
            "methodology":"مقایسه فقط با میانه قیمت پیشنهادی آگهی‌های ذخیره‌شده است، نه قیمت قطعی معامله. مرجع محله‌ای بر مرجع کل دسته اولویت دارد.",
            "opportunities":found}

def _matches(r, need):
    category = str(need.get("category") or "").strip()
    if category and category not in r["category"]: return False, [], 0
    areas = need.get("neighborhoods") or ([need["neighborhood"]] if need.get("neighborhood") else [])
    if areas and not any(str(n).strip() in r["neighborhood"] for n in areas): return False, [], 0
    price, area = r["total_price"], r["area"]
    bmin,bmax = number(need.get("budget_min")),number(need.get("budget_max"))
    amin,amax = number(need.get("area_min")),number(need.get("area_max"))
    rooms,ymin,ymax = number(need.get("rooms")),number(need.get("year_min")),number(need.get("year_max"))
    if bmin is not None and (price is None or price<bmin): return False,[],0
    if bmax is not None and (price is None or price>bmax): return False,[],0
    if amin is not None and (area is None or area<amin): return False,[],0
    if amax is not None and (area is None or area>amax): return False,[],0
    if rooms is not None and (r["rooms"] is None or r["rooms"]<rooms): return False,[],0
    if ymin is not None and (r["year"] is None or r["year"]<ymin): return False,[],0
    if ymax is not None and (r["year"] is None or r["year"]>ymax): return False,[],0
    score,reasons=50,[]
    if category: score+=15; reasons.append("نوع ملک")
    if areas: score+=20; reasons.append("محله")
    if bmax is not None: score+=10; reasons.append("بودجه")
    if amin is not None or amax is not None: score+=5; reasons.append("متراژ")
    if rooms is not None: reasons.append("تعداد اتاق")
    if ymin is not None or ymax is not None: reasons.append("سال ساخت")
    return True,reasons,min(score,100)

def match_buyer_needs(rows, need, limit=50):
    if not isinstance(need,dict): raise ValueError("niaze kharidar bayad JSON object bashad.")
    if not 1<=limit<=500: raise ValueError("tedade natayej bayad beyn 1 ta 500 bashad.")
    result=[]
    for r in rows:
        ok,reasons,score=_matches(r,need)
        if ok: result.append({**r,"match_score":score,"match_reasons":reasons})
    return sorted(result,key=lambda x:(-x["match_score"],x["total_price"] or float("inf")))[:limit]

def build_intelligence_report(db_path=DEFAULT_DB,min_samples=5,discount_threshold=10.0):
    rows=load_listings(db_path)
    report=analyze_opportunities(rows,min_samples,discount_threshold)
    cats,areas={},{}
    for r in rows:
        cats[r["category"]]=cats.get(r["category"],0)+1
        areas[r["neighborhood"]]=areas.get(r["neighborhood"],0)+1
    report["supply_by_category"]=dict(sorted(cats.items()))
    report["supply_by_neighborhood"]=dict(sorted(areas.items(),key=lambda x:(-x[1],x[0])))
    report["data_quality"]={"missing_price":sum(r["price_per_meter"] is None for r in rows),
      "missing_area":sum(r["area"] is None for r in rows),"missing_total_price":sum(r["total_price"] is None for r in rows),
      "unknown_neighborhood":sum(r["neighborhood"] in ("","نامشخص") for r in rows),
      "approximate_location":sum(r["approximate_location"]=="بله" for r in rows)}
    return report

def export_report(report,output_dir=OUT):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    jp,cp=out/"market_intelligence.json",out/"market_opportunities.csv"
    jp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=["token","title","category","neighborhood","area","total_price","price_per_meter",
            "reference_price_per_meter","discount_percent","opportunity_score","confidence","url"]
    with cp.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore"); w.writeheader(); w.writerows(report.get("opportunities",[]))
    return jp,cp

def main():
    p=argparse.ArgumentParser(description="tahlile forsat haye melki va tatbighe niaze kharidar")
    p.add_argument("--db",type=Path,default=DEFAULT_DB); p.add_argument("--min-samples",type=int,default=5)
    p.add_argument("--discount",type=float,default=10.0); p.add_argument("--need",type=Path)
    p.add_argument("--limit",type=int,default=50); a=p.parse_args()
    rows=load_listings(a.db)
    if a.need:
        need=json.loads(a.need.read_text(encoding="utf-8")); matches=match_buyer_needs(rows,need,a.limit)
        OUT.mkdir(parents=True,exist_ok=True); path=OUT/"buyer_matches.json"
        path.write_text(json.dumps({"need":need,"match_count":len(matches),"matches":matches},ensure_ascii=False,indent=2),encoding="utf-8")
        print(f"file haye motabegh: {len(matches)} | khoroji: {path}")
        for x in matches[:10]: print(f"{x['match_score']}% | {x['title']} | {x['neighborhood']} | {x['total_price'] or 'gheymat namoshakhas'}")
        return
    report=build_intelligence_report(a.db,a.min_samples,a.discount); jp,cp=export_report(report)
    print(f"agahi haye database: {report['listing_count']} | forsat ha: {report['opportunity_count']} | marjae nakafi: {report['insufficient_reference_count']}")
    print(f"gozaresh: {jp} | fehreste forsat ha: {cp}")

if __name__=="__main__": main()
