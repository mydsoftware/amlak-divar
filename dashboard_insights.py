#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""سبک‌سازی و تجمیع شاخص‌های بازار برای داشبورد وب و موبایل؛ فقط داده‌های ذخیره‌شده."""
from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _number(value: Any):
    if value is None or value == "":
        return None
    try:
        return float(str(value).translate(DIGITS).replace(",", "").replace("٬", "").strip())
    except (TypeError, ValueError):
        return None


def build_dashboard_insights(listings, snapshots=(), min_samples=5, discount_threshold=10.0):
    """Build transparent listing-price benchmarks; never label asking prices as sale prices."""
    if min_samples < 2:
        raise ValueError("حداقل نمونه باید ۲ یا بیشتر باشد.")
    if not 0 <= discount_threshold <= 80:
        raise ValueError("آستانه اختلاف باید بین صفر تا ۸۰ باشد.")

    grouped = defaultdict(list)
    by_category = defaultdict(list)
    valid = []
    missing_price = missing_area = missing_location = 0

    for item in listings:
        row = dict(item)
        price = _number(row.get("price_per_meter"))
        if price is None or price <= 0:
            missing_price += 1
            continue
        category = str(row.get("category") or "نامشخص").strip() or "نامشخص"
        neighborhood = str(row.get("neighborhood") or "نامشخص").strip() or "نامشخص"
        row.update(category=category, neighborhood=neighborhood, price_per_meter=price)
        grouped[(category, neighborhood)].append(row)
        by_category[category].append(row)
        valid.append(row)
        if _number(row.get("area")) is None:
            missing_area += 1
        if neighborhood == "نامشخص":
            missing_location += 1

    groups = []
    local_medians = {}
    category_medians = {}
    for key, rows in grouped.items():
        values = [row["price_per_meter"] for row in rows]
        median = float(statistics.median(values))
        local_medians[key] = median
        groups.append({
            "category": key[0], "neighborhood": key[1], "sample_size": len(values),
            "median_price_per_meter": round(median),
            "mean_price_per_meter": round(statistics.fmean(values)),
            "min_price_per_meter": round(min(values)),
            "max_price_per_meter": round(max(values)),
            "confidence": "زیاد" if len(values) >= 20 else ("متوسط" if len(values) >= min_samples else "کم"),
        })
    for category, rows in by_category.items():
        if len(rows) >= min_samples:
            category_medians[category] = float(statistics.median(
                row["price_per_meter"] for row in rows
            ))
    groups.sort(key=lambda row: (-row["sample_size"], row["category"], row["neighborhood"]))

    opportunities = []
    insufficient_reference = 0
    for row in valid:
        key = (row["category"], row["neighborhood"])
        reference = local_medians.get(key) if len(grouped[key]) >= min_samples else None
        reference_type = "محله و نوع ملک"
        confidence = "متوسط"
        if reference is None:
            reference = category_medians.get(row["category"])
            reference_type = "کل نوع ملک"
            confidence = "محدود"
        if reference is None or reference <= 0:
            insufficient_reference += 1
            continue
        discount = (reference - row["price_per_meter"]) / reference * 100
        if discount < discount_threshold:
            continue
        opportunities.append({
            "token": str(row.get("token") or ""),
            "title": str(row.get("title") or "بدون عنوان"),
            "category": row["category"],
            "neighborhood": row["neighborhood"],
            "area": _number(row.get("area")),
            "total_price": _number(row.get("total_price")),
            "price_per_meter": round(row["price_per_meter"]),
            "reference_price_per_meter": round(reference),
            "discount_percent": round(discount, 2),
            "reference_type": reference_type,
            "confidence": confidence,
            "url": str(row.get("url") or ""),
        })
    opportunities.sort(key=lambda row: (-row["discount_percent"], row["price_per_meter"]))

    history = sorted(
        [dict(row) for row in snapshots if row.get("median") is not None],
        key=lambda row: (str(row.get("category") or ""), str(row.get("neighborhood") or ""), str(row.get("date") or "")),
    )
    latest_by_group = defaultdict(list)
    for row in history:
        latest_by_group[(row.get("category"), row.get("neighborhood"))].append(row)
    trends = []
    for (category, neighborhood), rows in latest_by_group.items():
        if len(rows) < 2:
            continue
        previous, latest = rows[-2], rows[-1]
        old, new = _number(previous.get("median")), _number(latest.get("median"))
        if old is None or old <= 0 or new is None:
            continue
        trends.append({
            "category": category, "neighborhood": neighborhood,
            "previous_date": previous.get("date"), "latest_date": latest.get("date"),
            "previous_median": round(old), "latest_median": round(new),
            "change_percent": round((new - old) / old * 100, 2),
            "sample_size": latest.get("sample_size") or 0,
        })
    trends.sort(key=lambda row: abs(row["change_percent"]), reverse=True)

    prices = [row["price_per_meter"] for row in valid]
    return {
        "listing_count": len(listings),
        "priced_count": len(valid),
        "group_count": len(groups),
        "overall_median_price_per_meter": round(statistics.median(prices)) if prices else None,
        "groups": groups,
        "opportunities": opportunities,
        "trends": trends,
        "data_quality": {
            "missing_price_per_meter": missing_price,
            "missing_area": missing_area,
            "unknown_neighborhood": missing_location,
            "insufficient_reference_count": insufficient_reference,
        },
        "methodology": "همه قیمت‌ها، قیمت پیشنهادی آگهی‌ها هستند؛ فرصت‌ها فقط اختلاف با میانه نمونه‌های ذخیره‌شده را نشان می‌دهند و نیازمند بررسی سند، وضعیت بنا و موقعیت‌اند.",
        "min_samples": min_samples,
        "discount_threshold_percent": discount_threshold,
    }
