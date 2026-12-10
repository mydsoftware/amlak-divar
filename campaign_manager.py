#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رابط متنی فارسی برای مدیریت کمپین در ویندوز و Termux."""
from campaign_engine import (
    EVENT_TYPES, STATUSES, campaign_metrics, create_campaign,
    list_campaigns, record_event, set_campaign_status, update_actual_cost,
)


def ask(label: str, default: str = "") -> str:
    value = input(f"{label}" + (f" [{default}]" if default else "") + ": ").strip()
    return value or default


def show_campaigns():
    rows = list_campaigns()
    if not rows:
        print("Hanooz hich campaigni sabt nashode ast.")
        return
    for row in rows:
        print(f"#{row['id']} | {row['name']} | {row['city']} | {row['category']} | {row['status']} | {row['starts_at'] or 'bedoon shoroo'} تا {row['ends_at'] or 'bedoon payan'}")


def create():
    name = ask("نام کمپین")
    category = ask("حوزه/دسته", "املاک")
    city = ask("شهر", "دزفول")
    audience = ask("مخاطب هدف", "مالکان و متقاضیان")
    keywords = ask("کلمات کلیدی با ویرگول")
    budget = float(ask("بودجه برنامه‌ریزی‌شده (تومان)", "0").replace(",", ""))
    goal = ask("هدف کمپین", "جذب فایل و سرنخ معتبر")
    start = ask("تاریخ شروع YYYY-MM-DD (خالی=امروز)")
    end = ask("تاریخ پایان YYYY-MM-DD (خالی=bedoon payan)")
    variants = [x.strip() for x in ask("نسخه‌های پیام با | جدا شوند").split("|") if x.strip()]
    campaign_id = create_campaign(
        name, category=category, city=city, target_audience=audience,
        keywords=keywords, budget=budget, goal=goal,
        starts_at=start or None, ends_at=end or None,
        message_variants=variants,
    )
    print(f"Campaign ba ID {campaign_id} sakht shod.")


def change_status():
    show_campaigns()
    campaign_id = int(ask("شناسه کمپین"))
    print("vaziyat ha:", ", ".join(sorted(STATUSES)))
    value = ask("وضعیت جدید")
    set_campaign_status(campaign_id, value)
    print("vaziyat beroozresani shod.")


def show_metrics():
    show_campaigns()
    campaign_id = int(ask("شناسه کمپین"))
    result = campaign_metrics(campaign_id)
    for key, value in result.items():
        print(f"{key}: {value}")


def add_event():
    show_campaigns()
    campaign_id = int(ask("شناسه کمپین"))
    print("rooydad ha:", ", ".join(f"{key}={value}" for key, value in EVENT_TYPES.items()))
    event_type = ask("کد رویداد")
    lead_text = ask("شناسه سرنخ (اختیاری)")
    details = ask("توضیحات/نام نسخه پیام")
    event_id = record_event(
        campaign_id, event_type, lead_id=int(lead_text) if lead_text else None,
        details=details,
    )
    print(f"Rooydad {event_id} sabt shod.")


def update_cost():
    show_campaigns()
    campaign_id = int(ask("شناسه کمپین"))
    amount = float(ask("هزینه واقعی (تومان)").replace(",", ""))
    add = ask("به هزینه قبلی اضافه شود؟ (y/n)", "y").lower() == "y"
    update_actual_cost(campaign_id, amount, add=add)
    print("هزینه واقعی sabt shod.")


def main():
    actions = {
        "1": ("ساخت کمپین جدید", create),
        "2": ("فهرست کمپین‌ها", show_campaigns),
        "3": ("تغییر وضعیت کمپین", change_status),
        "4": ("شاخص‌های کمپین", show_metrics),
        "5": ("ثبت رویداد/پیگیری", add_event),
        "6": ("ثبت هزینه واقعی", update_cost),
    }
    while True:
        print("\n=== Modiriat Campaign haye Amlak ===")
        for key, (label, _) in actions.items():
            print(f"{key}) {label}")
        print("0) khorooj")
        choice = input("entekhab: ").strip()
        if choice == "0":
            return
        action = actions.get(choice)
        if not action:
            print("gozine namotabar ast.")
            continue
        try:
            action[1]()
        except (ValueError, KeyError) as exc:
            print(f"khata: {exc}")


if __name__ == "__main__":
    main()
