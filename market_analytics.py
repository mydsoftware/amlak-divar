#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""گزارش‌گیری آماری بازار مسکن از بانک آگهی‌های دیوار دزفول.

این ماژول فقط از داده‌های ذخیره‌شده استفاده می‌کند و هیچ قیمت یا معامله‌ای را
به‌عنوان قیمت قطعی معامله‌شده معرفی نمی‌کند؛ همه شاخص‌ها مربوط به آگهی‌ها هستند.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DB_FILE = Path("data/amlak.sqlite3")
REPORT_DIR = Path("output")
DIGIT_TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _number(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(str(value).translate(DIGIT_TRANSLATION).replace(",", "").replace("٬", "").strip())
    except (TypeError, ValueError):
        return None


def _quartile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def ensure_schema(conn: sqlite3.Connection) -> None:
    """افزودن جداول تحلیلی به‌صورت افزایشی و بدون حذف داده‌های قبلی."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS listing_observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            payload TEXT NOT NULL,
            UNIQUE(token, fingerprint)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS market_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date TEXT NOT NULL,
            category TEXT NOT NULL,
            neighborhood TEXT NOT NULL,
            sample_size INTEGER NOT NULL,
            median_price_per_meter REAL NOT NULL,
            q1_price_per_meter REAL NOT NULL,
            q3_price_per_meter REAL NOT NULL,
            mean_price_per_meter REAL NOT NULL,
            min_price_per_meter INTEGER NOT NULL,
            max_price_per_meter INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(snapshot_date, category, neighborhood)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_market_snapshots_group_date
        ON market_snapshots(category, neighborhood, snapshot_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_listing_observations_token_time
        ON listing_observations(token, observed_at)
    """)

    # Backfill one baseline observation for legacy listings. The unique
    # (token, fingerprint) constraint makes this migration safe to rerun.
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    if "listings" in tables:
        for record in conn.execute("SELECT token,payload,saved_at FROM listings").fetchall():
            token, payload, saved_at = record[0], record[1], record[2]
            if not token or not payload:
                continue
            try:
                parsed = json.loads(payload)
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if not isinstance(parsed, dict):
                continue
            try:
                canonical = json.dumps(
                    parsed, ensure_ascii=False, sort_keys=True,
                    default=str, separators=(",", ":")
                )
            except (TypeError, ValueError):
                continue
            fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            conn.execute(
                """INSERT OR IGNORE INTO listing_observations
                   (token, observed_at, fingerprint, payload)
                   VALUES (?, ?, ?, ?)""",
                (str(token), str(saved_at or datetime.now().isoformat()), fingerprint, payload),
            )
    conn.commit()


def _load_rows(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for record in conn.execute("SELECT token, payload FROM listings ORDER BY id"):
        try:
            row = json.loads(record["payload"] if isinstance(record, sqlite3.Row) else record[1])
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(row, dict):
            continue
        price = _number(row.get("قیمت_هر_متر"))
        if price is None or price <= 0:
            continue
        category = str(row.get("دسته") or "نامشخص").strip() or "نامشخص"
        neighborhood = str(row.get("محله_نقشه") or row.get("محدوده_نقشه") or row.get("محله") or "نامشخص").strip()
        result.append({
            "token": record["token"] if isinstance(record, sqlite3.Row) else record[0],
            "category": category,
            "neighborhood": neighborhood or "نامشخص",
            "price_per_meter": price,
            "area": _number(row.get("متراژ")),
            "total_price": _number(row.get("قیمت_کل")),
            "seller_type": str(row.get("نوع_آگهی_دهنده") or "نامشخص"),
            "published_at": str(row.get("تاریخ انتشار") or ""),
            "approximate_location": str(row.get("موقعیت_تقریبی") or ""),
        })
    return result


def build_market_report(conn: sqlite3.Connection, snapshot_date: Optional[date] = None,
                        persist: bool = True) -> Dict[str, Any]:
    """محاسبه شاخص‌های گروهی، تشخیص پرت‌ها و مقایسه با snapshot قبلی."""
    ensure_schema(conn)
    day = (snapshot_date or date.today()).isoformat()
    rows = _load_rows(conn)
    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["category"], row["neighborhood"]), []).append(row)

    groups: List[Dict[str, Any]] = []
    for (category, neighborhood), items in sorted(grouped.items()):
        values = [item["price_per_meter"] for item in items]
        median = float(statistics.median(values))
        q1, q3 = _quartile(values, 0.25), _quartile(values, 0.75)
        iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = [value for value in values if value < low or value > high]
        previous = conn.execute(
            """SELECT median_price_per_meter, snapshot_date FROM market_snapshots
               WHERE category=? AND neighborhood=? AND snapshot_date < ?
               ORDER BY snapshot_date DESC LIMIT 1""",
            (category, neighborhood, day),
        ).fetchone()
        previous_median = float(previous[0]) if previous else None
        change_pct = ((median - previous_median) / previous_median * 100
                      if previous_median and previous_median > 0 else None)
        groups.append({
            "snapshot_date": day,
            "category": category,
            "neighborhood": neighborhood,
            "sample_size": len(values),
            "median_price_per_meter": round(median),
            "q1_price_per_meter": round(q1),
            "q3_price_per_meter": round(q3),
            "mean_price_per_meter": round(statistics.fmean(values)),
            "min_price_per_meter": round(min(values)),
            "max_price_per_meter": round(max(values)),
            "outlier_count": len(outliers),
            "previous_snapshot_date": previous[1] if previous else None,
            "previous_median_price_per_meter": round(previous_median) if previous_median is not None else None,
            "change_percent": round(change_pct, 2) if change_pct is not None else None,
        })
        if persist:
            conn.execute(
                """INSERT INTO market_snapshots
                   (snapshot_date,category,neighborhood,sample_size,median_price_per_meter,
                    q1_price_per_meter,q3_price_per_meter,mean_price_per_meter,
                    min_price_per_meter,max_price_per_meter,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(snapshot_date,category,neighborhood) DO UPDATE SET
                    sample_size=excluded.sample_size,
                    median_price_per_meter=excluded.median_price_per_meter,
                    q1_price_per_meter=excluded.q1_price_per_meter,
                    q3_price_per_meter=excluded.q3_price_per_meter,
                    mean_price_per_meter=excluded.mean_price_per_meter,
                    min_price_per_meter=excluded.min_price_per_meter,
                    max_price_per_meter=excluded.max_price_per_meter,
                    created_at=excluded.created_at""",
                (day, category, neighborhood, len(values), round(median), round(q1), round(q3),
                 round(statistics.fmean(values)), round(min(values)), round(max(values)),
                 datetime.now().isoformat(timespec="seconds")),
            )
    if persist:
        conn.commit()

    total = len(rows)
    all_prices = [row["price_per_meter"] for row in rows]
    return {
        "snapshot_date": day,
        "listing_count": total,
        "group_count": len(groups),
        "groups": groups,
        "data_quality": {
            "missing_price_per_meter": max(0, conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0] - total),
            "approximate_location_count": sum(1 for row in rows if row["approximate_location"] == "بله"),
            "unknown_seller_count": sum(1 for row in rows if row["seller_type"] == "نامشخص"),
            "overall_median_price_per_meter": round(statistics.median(all_prices)) if all_prices else None,
        },
        "methodology": "شاخص‌ها از قیمت‌های درج‌شده در آگهی‌ها محاسبه شده‌اند، نه قیمت قطعی معاملات؛ داده پرت با قاعده ۱.۵ برابر IQR علامت‌گذاری می‌شود.",
    }


def export_market_report(report: Dict[str, Any], output_dir: Path = REPORT_DIR) -> Tuple[Path, Path]:
    """ذخیره گزارش کامل JSON و جدول گروهی CSV با UTF-8 BOM."""
    import csv

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "market_report.json"
    csv_path = output_dir / "market_neighborhoods.csv"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = [
        "snapshot_date", "category", "neighborhood", "sample_size",
        "median_price_per_meter", "q1_price_per_meter", "q3_price_per_meter",
        "mean_price_per_meter", "min_price_per_meter", "max_price_per_meter",
        "outlier_count", "previous_snapshot_date",
        "previous_median_price_per_meter", "change_percent",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(report.get("groups", []))
    return json_path, csv_path


def open_database(path: Path = DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    ensure_schema(conn)
    return conn
