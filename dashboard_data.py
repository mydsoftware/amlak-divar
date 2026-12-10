#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""دسترسی امن و سبک به داده‌های داشبورد محلی."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def as_float(value: Any):
    if value is None or value == "":
        return None
    try:
        return float(str(value).translate(DIGITS).replace(",", "").replace("٬", "").strip())
    except (TypeError, ValueError):
        return None


def load_dashboard_data(db_path: Path | str = Path("data/amlak.sqlite3")):
    """Return current listings and snapshots; never creates or mutates a database."""
    path = Path(db_path)
    if not path.exists():
        return [], []
    conn = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=5)
    try:
        tables = {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        if "listings" not in tables:
            return [], []
        listings = []
        for token, payload, saved_at in conn.execute(
            "SELECT token,payload,saved_at FROM listings ORDER BY id DESC"
        ):
            try:
                raw = json.loads(payload)
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if not isinstance(raw, dict):
                continue
            listings.append({
                "token": token,
                "title": raw.get("عنوان") or "بدون عنوان",
                "category": raw.get("دسته") or "نامشخص",
                "neighborhood": raw.get("محله_نقشه") or raw.get("محدوده_نقشه") or raw.get("محله") or "نامشخص",
                "area": as_float(raw.get("متراژ")),
                "total_price": as_float(raw.get("قیمت_کل")),
                "price_per_meter": as_float(raw.get("قیمت_هر_متر")),
                "year": raw.get("سال_ساخت"),
                "rooms": raw.get("تعداد_اتاق"),
                "seller_type": raw.get("نوع_آگهی_دهنده") or "نامشخص",
                "latitude": as_float(raw.get("عرض_جغرافیایی")),
                "longitude": as_float(raw.get("طول_جغرافیایی")),
                "approximate": raw.get("موقعیت_تقریبی") or "",
                "published_at": raw.get("تاریخ انتشار") or "",
                "url": raw.get("لینک") or (f"https://divar.ir/v/{token}" if token else ""),
                "saved_at": saved_at or "",
            })
        snapshots = []
        if "market_snapshots" in tables:
            for row in conn.execute("""
                SELECT snapshot_date,category,neighborhood,sample_size,
                       median_price_per_meter,mean_price_per_meter,
                       min_price_per_meter,max_price_per_meter
                FROM market_snapshots ORDER BY snapshot_date
            """):
                snapshots.append({
                    "date": row[0], "category": row[1], "neighborhood": row[2],
                    "sample_size": row[3], "median": row[4], "mean": row[5],
                    "minimum": row[6], "maximum": row[7],
                })
        return listings, snapshots
    finally:
        conn.close()
