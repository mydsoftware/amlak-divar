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
        print(f"#{row['id']} | {row['name']} | {row['city']} | {row['category']} | {row['status']} | {row['starts_at'] or 'bedoon shoroo'} ta {row['ends_at'] or 'bedoon payan'}")


def create():
    name = ask("name campaign")
    category = ask("hoze/daste", "amlak")
    city = ask("shahr", "Dezful")
    audience = ask("mokhatebe hadaf", "malekan va motaghazian")
    keywords = ask("kalamat kelidi ba virgool")
    budget = float(ask("budeje barname rizi shode (Toman)", "0").replace(",", ""))
    goal = ask("hadafe campaign", "jazbe file va sarnakh motabar")
    start = ask("tarikhe shoroo YYYY-MM-DD (khali=emrooz)")
    end = ask("tarikhe payan YYYY-MM-DD (khali=bedoon payan)")
    variants = [x.strip() for x in ask("noskhe haye payam ba | joda shavand").split("|") if x.strip()]
    campaign_id = create_campaign(
        name, category=category, city=city, target_audience=audience,
        keywords=keywords, budget=budget, goal=goal,
        starts_at=start or None, ends_at=end or None,
        message_variants=variants,
    )
    print(f"Campaign ba ID {campaign_id} sakht shod.")


def change_status():
    show_campaigns()
    campaign_id = int(ask("ID campaign"))
    print("vaziyat ha:", ", ".join(sorted(STATUSES)))
    value = ask("vaziyate jadid")
    set_campaign_status(campaign_id, value)
    print("vaziyat beroozresani shod.")


def show_metrics():
    show_campaigns()
    campaign_id = int(ask("ID campaign"))
    result = campaign_metrics(campaign_id)
    for key, value in result.items():
        print(f"{key}: {value}")


def add_event():
    show_campaigns()
    campaign_id = int(ask("ID campaign"))
    print("rooydad ha:", ", ".join(f"{key}={value}" for key, value in EVENT_TYPES.items()))
    event_type = ask("kode rooydad")
    lead_text = ask("ID sarnakh (ekhtiari)")
    details = ask("tozihat/name noskhe payam")
    event_id = record_event(
        campaign_id, event_type, lead_id=int(lead_text) if lead_text else None,
        details=details,
    )
    print(f"Rooydad {event_id} sabt shod.")


def update_cost():
    show_campaigns()
    campaign_id = int(ask("ID campaign"))
    amount = float(ask("hazine vaghei (Toman)").replace(",", ""))
    add = ask("be hazine ghabli ezafe shavad? (y/n)", "y").lower() == "y"
    update_actual_cost(campaign_id, amount, add=add)
    print("hazine vaghei sabt shod.")


def main():
    actions = {
        "1": ("sakht campaign jadid", create),
        "2": ("fehreste campaign ha", show_campaigns),
        "3": ("taghire vaziyate campaign", change_status),
        "4": ("shakhes haye campaign", show_metrics),
        "5": ("sabte rooydad/peygiri", add_event),
        "6": ("sabte hazine vaghei", update_cost),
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
