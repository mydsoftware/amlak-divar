#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پایش تغییر آگهی‌ها، ساخت هشدار محلی و استخراج قاعده‌محور ویژگی‌ها."""
from __future__ import annotations
import hashlib, json, re, sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def number(value: Any):
    if value is None or value == "": return None
    try: return float(str(value).translate(DIGITS).replace(",", "").replace("٬", "").strip())
    except (TypeError, ValueError): return None

def extract_listing_attributes(payload: dict[str, Any]) -> dict[str, Any]:
    """استخراج تکمیلی از فیلدهای ساختاریافته و متن؛ بدون حدس مقدار ناموجود."""
    description = str(payload.get("توضیحات") or payload.get("description") or "")
    title = str(payload.get("عنوان") or payload.get("title") or "")
    text = (title + " " + description).translate(DIGITS)
    area, rooms, year = number(payload.get("متراژ")), number(payload.get("تعداد_اتاق")), number(payload.get("سال_ساخت"))
    price = number(payload.get("قیمت_کل"))
    if area is None:
        m = re.search(r"(?:متراژ\s*[:：]?\s*)?(\d{2,4}(?:\.\d+)?)\s*(?:متر(?:مربع)?|متری)", text)
        if m: area = float(m.group(1))
    if rooms is None:
        m = re.search(r"(\d{1,2})\s*(?:خوابه|خواب)", text)
        if m: rooms = float(m.group(1))
    if year is None:
        m = re.search(r"(?:سال\s*ساخت|ساخت)\s*[:：]?\s*(13\d{2}|14\d{2})", text)
        if m: year = float(m.group(1))
    if price is None:
        m = re.search(r"(?:قیمت\s*کل|قیمت)\s*[:：]?\s*([\d,٬]+)", text)
        if m: price = number(m.group(1))
    ppm = number(payload.get("قیمت_هر_متر"))
    if ppm is None and area and price: ppm = price / area
    return {"area":area,"rooms":rooms,"year":year,"total_price":price,"price_per_meter":ppm,
            "neighborhood":str(payload.get("محله_نقشه") or payload.get("محدوده_نقشه") or payload.get("محله") or "نامشخص"),
            "category":str(payload.get("دسته") or "نامشخص")}

def _price(payload: dict[str, Any], key: str):
    attrs=extract_listing_attributes(payload)
    return attrs["total_price"] if key=="total_price" else attrs["price_per_meter"]

def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS listing_alerts(
      id INTEGER PRIMARY KEY AUTOINCREMENT, alert_key TEXT NOT NULL UNIQUE,
      alert_type TEXT NOT NULL, token TEXT NOT NULL, title TEXT NOT NULL DEFAULT '',
      message TEXT NOT NULL, old_value REAL, new_value REAL, created_at TEXT NOT NULL, read_at TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_listing_alerts_created ON listing_alerts(created_at DESC)")
    conn.execute("CREATE TABLE IF NOT EXISTS listing_monitor_state(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    conn.commit()


def _scan_duplicates(conn: sqlite3.Connection) -> int:
    """Find only high-confidence duplicates with identical title, area, location and asking price."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listings'").fetchone():
        return 0
    buckets: dict[tuple, list[tuple[str, str]]] = {}
    for token, raw in conn.execute("SELECT token,payload FROM listings"):
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        attrs = extract_listing_attributes(payload)
        title = re.sub(r"[^\w]+", "", str(payload.get("عنوان") or "").casefold())
        area, price = attrs["area"], attrs["total_price"]
        neighborhood, category = attrs["neighborhood"], attrs["category"]
        if len(title) < 8 or not area or not price or neighborhood == "نامشخص":
            continue
        signature = (title, category, neighborhood, round(area, 1), round(price, -4))
        buckets.setdefault(signature, []).append((str(token), str(payload.get("عنوان") or "")))
    created = 0
    for matches in buckets.values():
        if len(matches) < 2:
            continue
        matches.sort(key=lambda item: item[0])
        primary = matches[0][0]
        for token, title in matches[1:]:
            key = hashlib.sha256(f"duplicate:{primary}:{token}".encode()).hexdigest()
            cursor = conn.execute(
                """INSERT OR IGNORE INTO listing_alerts
                   (alert_key,alert_type,token,title,message,created_at)
                   VALUES(?,?,?,?,?,?)""",
                (key, "possible_duplicate", token, title,
                 f"مشخصات این آگهی با آگهی {primary} کاملاً یکسان است؛ تکراری بودن را بررسی کنید.",
                 datetime.now().astimezone().isoformat(timespec="seconds")),
            )
            created += max(0, cursor.rowcount)
    return created

def scan_database(db_path: str | Path = Path("data/amlak.sqlite3")) -> dict[str, int | bool]:
    path=Path(db_path)
    if not path.exists(): return {"baseline_initialized":False,"new_listings":0,"price_changes":0,"alerts":0}
    conn=sqlite3.connect(path,timeout=20); conn.row_factory=sqlite3.Row
    try:
        tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "listing_observations" not in tables: return {"baseline_initialized":False,"new_listings":0,"price_changes":0,"alerts":0}
        ensure_schema(conn); conn.execute("BEGIN IMMEDIATE")
        state=conn.execute("SELECT value FROM listing_monitor_state WHERE key='last_observation_id'").fetchone()
        if state is None:
            maximum=conn.execute("SELECT COALESCE(MAX(id),0) FROM listing_observations").fetchone()[0]
            conn.execute("INSERT INTO listing_monitor_state(key,value) VALUES('last_observation_id',?)",(str(maximum),))
            duplicate_count = _scan_duplicates(conn)
            conn.commit()
            return {"baseline_initialized":True,"new_listings":0,"price_changes":0,
                    "duplicates":duplicate_count,"alerts":duplicate_count}
        cursor=int(state["value"])
        rows=conn.execute("SELECT id,token,payload FROM listing_observations WHERE id>? ORDER BY id",(cursor,)).fetchall()
        counts={"baseline_initialized":False,"new_listings":0,"price_changes":0,"duplicates":0,"alerts":0}
        for current in rows:
            try: payload=json.loads(current["payload"])
            except (TypeError,ValueError): continue
            if not isinstance(payload,dict): continue
            previous=conn.execute("SELECT payload FROM listing_observations WHERE token=? AND id<? ORDER BY id DESC LIMIT 1",(current["token"],current["id"])).fetchone()
            alert_type,old_value,new_value=None,None,None
            if previous is None:
                alert_type="new_listing"; message="آگهی جدید در پایش اخیر شناسایی شد."; counts["new_listings"]+=1
            else:
                try: old_payload=json.loads(previous["payload"])
                except (TypeError,ValueError): old_payload={}
                old_value,new_value=_price(old_payload,"total_price"),_price(payload,"total_price")
                old_ppm,new_ppm=_price(old_payload,"price_per_meter"),_price(payload,"price_per_meter")
                if old_value!=new_value or old_ppm!=new_ppm:
                    alert_type="price_change"
                    if old_value and new_value and new_value<old_value: message="قیمت پیشنهادی آگهی کاهش یافته است."
                    elif old_value and new_value and new_value>old_value: message="قیمت پیشنهادی آگهی افزایش یافته است."
                    else: message="اطلاعات قیمت آگهی تغییر کرده است."
                    counts["price_changes"]+=1
            if alert_type:
                key=hashlib.sha256(f"{current['id']}:{alert_type}".encode()).hexdigest()
                conn.execute("""INSERT OR IGNORE INTO listing_alerts
                  (alert_key,alert_type,token,title,message,old_value,new_value,created_at)
                  VALUES(?,?,?,?,?,?,?,?)""",
                  (key,alert_type,current["token"],str(payload.get("عنوان") or ""),message,old_value,new_value,
                   datetime.now().astimezone().isoformat(timespec="seconds")))
                counts["alerts"]+=1
        counts["duplicates"] = _scan_duplicates(conn)
        counts["alerts"] += counts["duplicates"]
        if rows: cursor=max(int(r["id"]) for r in rows)
        conn.execute("UPDATE listing_monitor_state SET value=? WHERE key='last_observation_id'",(str(cursor),))
        conn.commit()
        return counts
    except Exception: conn.rollback(); raise
    finally: conn.close()

def list_alerts(db_path: str | Path = Path("data/amlak.sqlite3"), limit: int = 100) -> list[dict[str, Any]]:
    path=Path(db_path)
    if not path.exists(): return []
    conn=sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro",uri=True,timeout=5); conn.row_factory=sqlite3.Row
    try:
        tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "listing_alerts" not in tables: return []
        return [dict(r) for r in conn.execute("SELECT * FROM listing_alerts ORDER BY id DESC LIMIT ?",(max(1,min(500,limit)),))]
    finally: conn.close()

def unread_count(db_path: str | Path = Path("data/amlak.sqlite3")) -> int:
    path=Path(db_path)
    if not path.exists(): return 0
    conn=sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro",uri=True,timeout=5)
    try:
        exists=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listing_alerts'").fetchone()
        return int(conn.execute("SELECT COUNT(*) FROM listing_alerts WHERE read_at IS NULL").fetchone()[0]) if exists else 0
    finally: conn.close()

def export_alert_report(db_path: str | Path, output_path: str | Path) -> Path:
    target=Path(output_path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(list_alerts(db_path,500),ensure_ascii=False,indent=2),encoding="utf-8")
    return target
