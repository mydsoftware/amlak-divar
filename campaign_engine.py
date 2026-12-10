#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""موتور محلی مدیریت کمپین‌های بازاریابی؛ بدون ارسال خودکار پیام."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DEFAULT_DB = DEFAULT_ROOT / "agent divar" / "data" / "leads.sqlite3"
STATUSES = {"draft", "scheduled", "active", "paused", "completed", "archived"}
EVENT_TYPES = {
    "lead": "ثبت سرنخ",
    "qualified": "سرنخ معتبر",
    "follow_up": "پیگیری",
    "customer": "مشتری جدید",
    "conversion": "تبدیل",
    "variant": "انتخاب نسخه پیام",
    "note": "یادداشت",
}
VALID_CONSENT = {"رضایت ثبت‌شده", "درخواست تماس داده"}


def _validate_date(value: str | None, field: str) -> str | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{field} bayad be shekle YYYY-MM-DD bashad.") from exc


def connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=15000")
    ensure_schema(con)
    return con


def ensure_schema(con: sqlite3.Connection) -> None:
    con.executescript("""
    CREATE TABLE IF NOT EXISTS campaigns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT '',
        city TEXT NOT NULL DEFAULT '',
        keywords TEXT NOT NULL DEFAULT '',
        message_template TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        campaign_id INTEGER,
        ad_url TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL DEFAULT '',
        category TEXT NOT NULL DEFAULT '',
        city TEXT NOT NULL DEFAULT '',
        public_contact TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        consent_status TEXT NOT NULL DEFAULT 'نامشخص',
        stage TEXT NOT NULL DEFAULT 'جدید',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(campaign_id) REFERENCES campaigns(id)
    );
    CREATE TABLE IF NOT EXISTS campaign_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        campaign_id INTEGER NOT NULL,
        lead_id INTEGER,
        event_type TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE,
        FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE SET NULL
    );
    """)
    columns = {row["name"] for row in con.execute("PRAGMA table_info(campaigns)")}
    additions = {
        "target_audience": "TEXT NOT NULL DEFAULT ''",
        "budget": "REAL NOT NULL DEFAULT 0",
        "actual_cost": "REAL NOT NULL DEFAULT 0",
        "goal": "TEXT NOT NULL DEFAULT ''",
        "starts_at": "TEXT",
        "ends_at": "TEXT",
        "status": "TEXT NOT NULL DEFAULT 'draft'",
        "message_variants": "TEXT NOT NULL DEFAULT '[]'",
        "updated_at": "TEXT",
    }
    for name, declaration in additions.items():
        if name not in columns:
            con.execute(f"ALTER TABLE campaigns ADD COLUMN {name} {declaration}")
    con.execute("CREATE INDEX IF NOT EXISTS idx_leads_campaign ON leads(campaign_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_campaign_events_campaign_date ON campaign_events(campaign_id, occurred_at)")
    con.commit()


def refresh_scheduled_statuses(con: sqlite3.Connection, today: date | None = None) -> None:
    today = today or date.today()
    rows = con.execute(
        "SELECT id,status,starts_at,ends_at FROM campaigns WHERE status IN ('scheduled','active')"
    ).fetchall()
    for row in rows:
        status = row["status"]
        start = date.fromisoformat(row["starts_at"]) if row["starts_at"] else None
        end = date.fromisoformat(row["ends_at"]) if row["ends_at"] else None
        next_status = status
        if end and today > end:
            next_status = "completed"
        elif start and today < start:
            next_status = "scheduled"
        elif (not start or today >= start) and (not end or today <= end):
            next_status = "active"
        if next_status != status:
            con.execute(
                "UPDATE campaigns SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (next_status, row["id"]),
            )
    con.commit()


def create_campaign(
    name: str,
    *,
    category: str = "",
    city: str = "دزفول",
    keywords: str = "",
    target_audience: str = "",
    budget: float = 0,
    goal: str = "",
    starts_at: str | None = None,
    ends_at: str | None = None,
    message_variants: list[str] | None = None,
    db_path: str | Path = DEFAULT_DB,
) -> int:
    name = name.strip()
    if not name:
        raise ValueError("name campaign elzami ast.")
    if budget < 0:
        raise ValueError("budget nemitavanad manfi bashad.")
    start = _validate_date(starts_at, "tarikhe shoroo")
    end = _validate_date(ends_at, "tarikhe payan")
    if start and end and end < start:
        raise ValueError("tarikhe payan nemitavanad ghabl az tarikhe shoroo bashad.")
    variants = [str(x).strip() for x in (message_variants or []) if str(x).strip()]
    if len(variants) > 5:
        raise ValueError("hadaksar 5 noskhe payam mojaz ast.")
    if any(len(x) > 1000 for x in variants):
        raise ValueError("toole har noskhe payam nabayad bishtar az 1000 character bashad.")
    today = date.today()
    status = "scheduled" if start and today < date.fromisoformat(start) else "active"
    if end and today > date.fromisoformat(end):
        status = "completed"
    with connect(db_path) as con:
        cur = con.execute("""
            INSERT INTO campaigns(
                name,category,city,keywords,message_template,target_audience,
                budget,goal,starts_at,ends_at,status,message_variants,updated_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        """, (
            name, category.strip(), city.strip(), keywords.strip(),
            variants[0] if variants else "", target_audience.strip(),
            float(budget), goal.strip(), start, end, status,
            json.dumps(variants, ensure_ascii=False),
        ))
        return int(cur.lastrowid)


def set_campaign_status(
    campaign_id: int, status: str, db_path: str | Path = DEFAULT_DB
) -> None:
    if status not in STATUSES:
        raise ValueError(f"vaziyat namotabar ast: {status}")
    with connect(db_path) as con:
        cur = con.execute(
            "UPDATE campaigns SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (status, campaign_id),
        )
        if cur.rowcount == 0:
            raise ValueError("campaign peyda nashod.")


def update_actual_cost(
    campaign_id: int,
    amount: float,
    *,
    add: bool = False,
    db_path: str | Path = DEFAULT_DB,
) -> None:
    if amount < 0:
        raise ValueError("hazine nemitavanad manfi bashad.")
    with connect(db_path) as con:
        if not con.execute("SELECT 1 FROM campaigns WHERE id=?", (campaign_id,)).fetchone():
            raise ValueError("campaign peyda nashod.")
        if add:
            con.execute(
                "UPDATE campaigns SET actual_cost=actual_cost + ?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (float(amount), campaign_id),
            )
        else:
            con.execute(
                "UPDATE campaigns SET actual_cost=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (float(amount), campaign_id),
            )


def record_event(
    campaign_id: int,
    event_type: str,
    *,
    lead_id: int | None = None,
    details: str = "",
    db_path: str | Path = DEFAULT_DB,
) -> int:
    if event_type not in EVENT_TYPES:
        raise ValueError("noe rooydad motabar nist.")
    with connect(db_path) as con:
        if not con.execute("SELECT 1 FROM campaigns WHERE id=?", (campaign_id,)).fetchone():
            raise ValueError("campaign peyda nashod.")
        if lead_id is not None:
            lead = con.execute(
                "SELECT campaign_id FROM leads WHERE id=?", (lead_id,)
            ).fetchone()
            if not lead or lead["campaign_id"] != campaign_id:
                raise ValueError("sarnakh be in campaign taallogh nadarad.")
        cur = con.execute(
            "INSERT INTO campaign_events(campaign_id,lead_id,event_type,details) VALUES(?,?,?,?)",
            (campaign_id, lead_id, event_type, details.strip()),
        )
        return int(cur.lastrowid)


def campaign_metrics(campaign_id: int, db_path: str | Path = DEFAULT_DB) -> dict[str, Any]:
    with connect(db_path) as con:
        campaign = con.execute("SELECT * FROM campaigns WHERE id=?", (campaign_id,)).fetchone()
        if not campaign:
            raise ValueError("campaign peyda nashod.")
        leads = con.execute(
            "SELECT consent_status,stage FROM leads WHERE campaign_id=?", (campaign_id,)
        ).fetchall()
        total = len(leads)
        qualified = sum(row["consent_status"] in VALID_CONSENT for row in leads)
        customers = sum(row["stage"] == "مشتری" for row in leads)
        event_counts = {row["event_type"]: row["count"] for row in con.execute(
            "SELECT event_type,COUNT(*) AS count FROM campaign_events WHERE campaign_id=? GROUP BY event_type",
            (campaign_id,),
        )}
        followups = event_counts.get("follow_up", 0)
        conversions = max(event_counts.get("conversion", 0), customers)
        cost = float(campaign["actual_cost"] or 0)
        return {
            "campaign_id": campaign_id,
            "name": campaign["name"],
            "status": campaign["status"],
            "budget": float(campaign["budget"] or 0),
            "actual_cost": cost,
            "leads": total,
            "qualified_leads": qualified,
            "customers": customers,
            "followups": followups,
            "conversions": conversions,
            "qualified_rate": round(qualified * 100 / total, 2) if total else 0.0,
            "conversion_rate": round(conversions * 100 / qualified, 2) if qualified else 0.0,
            "cost_per_lead": round(cost / total, 2) if total else 0.0,
            "events": event_counts,
        }


def list_campaigns(db_path: str | Path = DEFAULT_DB) -> list[dict[str, Any]]:
    with connect(db_path) as con:
        refresh_scheduled_statuses(con)
        rows = con.execute("SELECT id,name,city,category,status,starts_at,ends_at FROM campaigns ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]


def _json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser(description="Campaign management engine")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="masire database CRM")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create", help="sakht campaign")
    create.add_argument("--name", required=True)
    create.add_argument("--category", default="")
    create.add_argument("--city", default="Dezful")
    create.add_argument("--keywords", default="")
    create.add_argument("--audience", default="")
    create.add_argument("--budget", type=float, default=0)
    create.add_argument("--goal", default="")
    create.add_argument("--start")
    create.add_argument("--end")
    create.add_argument("--variant", action="append", default=[])

    status = sub.add_parser("status", help="taghire vaziyate campaign")
    status.add_argument("campaign_id", type=int)
    status.add_argument("value", choices=sorted(STATUSES))

    event = sub.add_parser("event", help="sabte taamol/peygiri")
    event.add_argument("campaign_id", type=int)
    event.add_argument("type", choices=sorted(EVENT_TYPES))
    event.add_argument("--lead-id", type=int)
    event.add_argument("--details", default="")

    cost = sub.add_parser("cost", help="sabte hazine vagheie campaign")
    cost.add_argument("campaign_id", type=int)
    cost.add_argument("amount", type=float)
    cost.add_argument("--add", action="store_true", help="ezafe kardan be hazine ghabli; dar gheire in soorat meghdar jaygozin mishavad")

    metrics = sub.add_parser("metrics", help="shakhes haye yek campaign")
    metrics.add_argument("campaign_id", type=int)

    sub.add_parser("list", help="fehreste campaign ha")

    args = parser.parse_args()
    try:
        if args.command == "create":
            result = create_campaign(
                args.name, category=args.category, city=args.city,
                keywords=args.keywords, target_audience=args.audience,
                budget=args.budget, goal=args.goal, starts_at=args.start,
                ends_at=args.end, message_variants=args.variant, db_path=args.db,
            )
            _json({"created": True, "campaign_id": result})
        elif args.command == "status":
            set_campaign_status(args.campaign_id, args.value, args.db)
            _json({"updated": True, "campaign_id": args.campaign_id, "status": args.value})
        elif args.command == "cost":
            update_actual_cost(args.campaign_id, args.amount, add=args.add, db_path=args.db)
            _json({"updated": True, "campaign_id": args.campaign_id, "amount": args.amount, "mode": "add" if args.add else "set"})
        elif args.command == "event":
            result = record_event(
                args.campaign_id, args.type, lead_id=args.lead_id,
                details=args.details, db_path=args.db,
            )
            _json({"recorded": True, "event_id": result})
        elif args.command == "metrics":
            _json(campaign_metrics(args.campaign_id, args.db))
        else:
            _json(list_campaigns(args.db))
    except (ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
