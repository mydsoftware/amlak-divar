# -*- coding: utf-8 -*-
"""صف خودکارسازی پایدار، زمان‌بندی، اولویت سرنخ و دستیار فارسی."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
os.chdir(ROOT)
DATA = ROOT / "data"
DB = DATA / "automation.sqlite3"
CRM_DB = ROOT / "agent divar" / "data" / "leads.sqlite3"
STOP = threading.Event()
PAUSE = threading.Event()
TASK_TYPES = {"scrape", "monitor_listings", "market_report", "market_intelligence", "campaign_report", "backup", "daily_report"}


def connect(db_path: str | Path = DB) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=20000")
    con.execute("""
    CREATE TABLE IF NOT EXISTS automation_tasks(
      id INTEGER PRIMARY KEY AUTOINCREMENT, task_type TEXT NOT NULL,
      payload TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'queued',
      priority INTEGER NOT NULL DEFAULT 50, attempts INTEGER NOT NULL DEFAULT 0,
      max_attempts INTEGER NOT NULL DEFAULT 3, due_at TEXT NOT NULL,
      recurring_minutes INTEGER, last_error TEXT NOT NULL DEFAULT '',
      worker_id TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
    )""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_automation_due ON automation_tasks(status,due_at,priority)")
    con.execute("""
    CREATE TABLE IF NOT EXISTS automation_control(
      key TEXT PRIMARY KEY, value TEXT NOT NULL
    )""")
    con.commit()
    return con


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def enqueue(task_type: str, payload: dict[str, Any] | None = None, *,
            due_at: str | None = None, priority: int = 50,
            max_attempts: int = 3, recurring_minutes: int | None = None,
            db_path: str | Path = DB) -> int:
    if task_type not in TASK_TYPES:
        raise ValueError(f"noe vazife namotabar ast: {task_type}")
    if not 1 <= max_attempts <= 10:
        raise ValueError("tedade talash bayad beyn 1 ta 10 bashad.")
    if recurring_minutes is not None and recurring_minutes < 60:
        raise ValueError("fasele tekrar bayad hadaghal 60 daghighe bashad.")
    due = due_at or now_iso()
    datetime.fromisoformat(due)
    con = connect(db_path)
    try:
        cur = con.execute(
            """INSERT INTO automation_tasks(task_type,payload,priority,max_attempts,due_at,
               recurring_minutes,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (task_type, json.dumps(payload or {}, ensure_ascii=False), priority,
             max_attempts, due, recurring_minutes, now_iso(), now_iso()),
        )
        con.commit()
        return int(cur.lastrowid)
    finally:
        con.close()


def list_tasks(db_path: str | Path = DB, limit: int = 100) -> list[dict[str, Any]]:
    con = connect(db_path)
    try:
        return [dict(row) for row in con.execute(
            "SELECT * FROM automation_tasks ORDER BY CASE status WHEN 'running' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,priority,due_at LIMIT ?",
            (limit,),
        )]
    finally:
        con.close()


def set_paused(paused: bool, db_path: str | Path = DB) -> None:
    con = connect(db_path)
    try:
        con.execute("INSERT INTO automation_control(key,value) VALUES('paused',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    ("1" if paused else "0",))
        con.commit()
    finally:
        con.close()
    if paused:
        PAUSE.set()
    else:
        PAUSE.clear()


def is_paused(db_path: str | Path = DB) -> bool:
    con = connect(db_path)
    try:
        row = con.execute("SELECT value FROM automation_control WHERE key='paused'").fetchone()
        return bool(row and row["value"] == "1")
    finally:
        con.close()


def _claim(db_path: str | Path, worker_id: str) -> dict[str, Any] | None:
    con = connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            """SELECT * FROM automation_tasks WHERE status='queued' AND due_at<=?
               ORDER BY priority ASC,due_at ASC,id ASC LIMIT 1""", (now_iso(),)
        ).fetchone()
        if not row:
            con.commit()
            return None
        changed = con.execute(
            """UPDATE automation_tasks SET status='running',attempts=attempts+1,
               worker_id=?,started_at=?,updated_at=? WHERE id=? AND status='queued'""",
            (worker_id, now_iso(), now_iso(), row["id"]),
        ).rowcount
        con.commit()
        if not changed:
            return None
        result = dict(row)
        result["attempts"] += 1
        result["payload"] = json.loads(result["payload"])
        return result
    finally:
        con.close()


def _finish(task: dict[str, Any], *, success: bool, error: str = "",
            db_path: str | Path = DB) -> None:
    con = connect(db_path)
    try:
        if success:
            con.execute(
                "UPDATE automation_tasks SET status='completed',last_error='',finished_at=?,updated_at=? WHERE id=?",
                (now_iso(), now_iso(), task["id"]),
            )
            if task.get("recurring_minutes"):
                next_due = datetime.now().astimezone() + timedelta(minutes=int(task["recurring_minutes"]))
                con.execute(
                    """INSERT INTO automation_tasks(task_type,payload,status,priority,max_attempts,due_at,
                       recurring_minutes,created_at,updated_at) VALUES(?,?,'queued',?,?,?,?,?,?)""",
                    (task["task_type"], json.dumps(task["payload"], ensure_ascii=False),
                     task["priority"], task["max_attempts"], next_due.isoformat(timespec="seconds"),
                     task["recurring_minutes"], now_iso(), now_iso()),
                )
        elif task["attempts"] < task["max_attempts"]:
            delay = min(3600, 30 * (2 ** (task["attempts"] - 1)))
            due = (datetime.now().astimezone() + timedelta(seconds=delay)).isoformat(timespec="seconds")
            con.execute(
                "UPDATE automation_tasks SET status='queued',due_at=?,last_error=?,updated_at=?,worker_id='' WHERE id=?",
                (due, error[:2000], now_iso(), task["id"]),
            )
        else:
            con.execute(
                "UPDATE automation_tasks SET status='failed',last_error=?,finished_at=?,updated_at=? WHERE id=?",
                (error[:2000], now_iso(), now_iso(), task["id"]),
            )
        con.commit()
    finally:
        con.close()


def execute_task(task: dict[str, Any]) -> None:
    kind, payload = task["task_type"], task["payload"]
    if kind in {"scrape", "monitor_listings"}:
        import scrape_dezful as scraper
        from datetime import date as date_type
        state = scraper.load_state()
        settings = {
            "start_date": payload.get("start_date"),
            "end_date": payload.get("end_date"),
            "date_filter_enabled": bool(payload.get("start_date") and payload.get("end_date")),
            "districts": payload.get("districts") or None,
            "map_bbox": payload.get("bbox"),
            "city_id": payload.get("city_id", scraper.DEZFUL_CITY_ID),
        }
        state["settings"] = settings
        scraper.save_state(state)
        conn = scraper.db_connect()
        try:
            scraper.process_extraction(
                conn, state, payload.get("targets", {"apartment-sell": 100, "house-villa-sell": 100, "plot-old": 100}),
                date_type.fromisoformat(payload["start_date"]) if payload.get("start_date") else None,
                date_type.fromisoformat(payload["end_date"]) if payload.get("end_date") else None,
                settings["city_id"], settings["districts"], settings["map_bbox"],
            )
            scraper.export_excel(conn)
        finally:
            conn.close()
        if kind == "monitor_listings":
            from listing_monitor import scan_database, export_alert_report
            result = scan_database(DATA / "amlak.sqlite3")
            out = ROOT / "output" / "listing-monitor.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            export_alert_report(DATA / "amlak.sqlite3", ROOT / "output" / "listing-alerts.json")
            from market_intelligence import build_intelligence_report, export_report
            report = build_intelligence_report(DATA / "amlak.sqlite3")
            export_report(report, ROOT / "output")
        return
    if kind == "market_report":
        subprocess.run([sys.executable, str(ROOT / "market_report.py")], cwd=ROOT, check=True, timeout=3600)
    elif kind == "market_intelligence":
        from market_intelligence import build_intelligence_report, export_report
        report = build_intelligence_report(ROOT / "data" / "amlak.sqlite3")
        export_report(report, ROOT / "output")
    elif kind == "campaign_report":
        subprocess.run([sys.executable, str(ROOT / "campaign_reports.py")], cwd=ROOT, check=True, timeout=3600)
    elif kind == "backup":
        from product_tools import create_backup
        create_backup()
    elif kind == "daily_report":
        report = build_daily_summary()
        out = ROOT / "output" / f"daily-summary-{date.today().isoformat()}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def recover_stale_tasks(db_path: str | Path = DB, stale_minutes: int = 240) -> int:
    cutoff = (datetime.now().astimezone() - timedelta(minutes=stale_minutes)).isoformat(timespec="seconds")
    con = connect(db_path)
    try:
        changed = con.execute(
            """UPDATE automation_tasks SET status='queued',worker_id='',due_at=?,last_error='بازیابی وظیفه پس از توقف غیرمنتظره worker',updated_at=?
               WHERE status='running' AND COALESCE(started_at,'') < ?""",
            (now_iso(), now_iso(), cutoff),
        ).rowcount
        con.commit()
        return changed
    finally:
        con.close()


def schedule_daily_jobs(db_path: str | Path = DB) -> list[int]:
    existing = list_tasks(db_path, limit=500)
    signatures = {(x["task_type"], x["recurring_minutes"]) for x in existing if x["status"] in {"queued", "running"}}
    created = []
    for kind in ("market_report", "market_intelligence", "campaign_report", "backup", "daily_report"):
        if (kind, 1440) not in signatures:
            created.append(enqueue(kind, recurring_minutes=1440, priority=30, db_path=db_path))
    if ("monitor_listings", 360) not in signatures:
        payload = {"targets": {"apartment-sell": 50, "house-villa-sell": 50, "plot-old": 50}, "districts": []}
        created.append(enqueue("monitor_listings", payload, recurring_minutes=360,
                               priority=20, max_attempts=2, db_path=db_path))
    return created


def main_worker_loop(poll_seconds: float = 5, db_path: str | Path = DB) -> None:
    recover_stale_tasks(db_path)
    print("Worker faal shod; baraye tavaqof Ctrl+C ra bezanid.")
    try:
        while True:
            if not is_paused(db_path) and not run_once(db_path):
                time.sleep(max(1, poll_seconds))
    except KeyboardInterrupt:
        print("Worker motavaqef shod.")


def run_once(db_path: str | Path = DB) -> bool:
    if is_paused(db_path):
        return False
    task = _claim(Path(db_path), f"{uuid.uuid4().hex[:8]}-{threading.get_ident()}")
    if not task:
        return False
    try:
        execute_task(task)
        _finish(task, success=True, db_path=db_path)
    except Exception as exc:
        _finish(task, success=False, error=f"{type(exc).__name__}: {exc}", db_path=db_path)
    return True


class AutomationWorker(threading.Thread):
    def __init__(self, db_path: str | Path = DB, poll_seconds: float = 3):
        super().__init__(daemon=True, name="amlak-automation-worker")
        self.db_path = Path(db_path)
        self.poll_seconds = max(1, poll_seconds)
        self.stop_event = threading.Event()

    def run(self) -> None:
        while not self.stop_event.is_set():
            if not is_paused(self.db_path):
                worked = run_once(self.db_path)
                if worked:
                    continue
            self.stop_event.wait(self.poll_seconds)

    def stop(self) -> None:
        self.stop_event.set()


def prioritize_leads(db_path: str | Path = CRM_DB, limit: int = 30) -> list[dict[str, Any]]:
    path = Path(db_path)
    if not path.exists():
        return []
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        rows = [dict(x) for x in con.execute(
            """SELECT id,campaign_id,title,category,city,ad_url,consent_status,stage,notes,created_at
               FROM leads WHERE stage NOT IN ('مشتری','عدم تمایل','بایگانی')"""
        )]
    finally:
        con.close()
    now = datetime.now()
    for row in rows:
        score, reasons = 0, []
        consent = row["consent_status"]
        if consent == "درخواست تماس داده":
            score += 60; reasons.append("درخواست تماس مستقیم")
        elif consent == "رضایت ثبت‌شده":
            score += 45; reasons.append("رضایت ثبت‌شده")
        elif consent == "عدم رضایت":
            score -= 100; reasons.append("عدم رضایت؛ پیگیری ممنوع")
        stage = row["stage"]
        if stage in {"جدید", "بررسی‌نشده"}:
            score += 15; reasons.append("هنوز بررسی/پیگیری نشده")
        elif stage == "مشتری علاقه‌مند":
            score += 25; reasons.append("علاقه‌مندی ثبت‌شده")
        try:
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00")).replace(tzinfo=None)
            age = max(0, (now - created).days)
            score += max(0, 20 - age)
            if age <= 2: reasons.append("سرنخ تازه")
        except (ValueError, TypeError):
            pass
        if consent not in {"درخواست تماس داده", "رضایت ثبت‌شده"}:
            score = min(score, 20)
        row["priority_score"] = score
        row["priority_reasons"] = reasons
        if consent == "عدم رضایت":
            row["next_action"] = "عدم تماس؛ فقط نگهداری وضعیت منع تماس"
        elif consent in {"درخواست تماس داده", "رضایت ثبت‌شده"}:
            row["next_action"] = "تماس انسانی در ساعات مناسب و ثبت نتیجه"
        else:
            row["next_action"] = "ابتدا رضایت/درخواست تماس را ثبت کنید؛ فعلاً تماس نگیرید"
    return sorted(rows, key=lambda x: (-x["priority_score"], x["id"]))[:limit]


def build_daily_summary() -> dict[str, Any]:
    summary: dict[str, Any] = {"date": date.today().isoformat(), "ads": 0, "leads": 0,
                               "qualified_leads": 0, "customers": 0, "pending_tasks": 0,
                               "failed_tasks": 0, "top_leads": prioritize_leads(limit=5)}
    ads_db = ROOT / "data" / "amlak.sqlite3"
    if ads_db.exists():
        con = sqlite3.connect(f"file:{ads_db.resolve().as_posix()}?mode=ro", uri=True)
        try:
            if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='listings'").fetchone():
                summary["ads"] = con.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        finally:
            con.close()
    if CRM_DB.exists():
        con = sqlite3.connect(f"file:{CRM_DB.resolve().as_posix()}?mode=ro", uri=True)
        try:
            if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='leads'").fetchone():
                summary["leads"] = con.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
                summary["qualified_leads"] = con.execute(
                    "SELECT COUNT(*) FROM leads WHERE consent_status IN ('رضایت ثبت‌شده','درخواست تماس داده')"
                ).fetchone()[0]
                summary["customers"] = con.execute("SELECT COUNT(*) FROM leads WHERE stage='مشتری'").fetchone()[0]
        finally:
            con.close()
    con = connect()
    try:
        summary["pending_tasks"] = con.execute("SELECT COUNT(*) FROM automation_tasks WHERE status IN ('queued','running')").fetchone()[0]
        summary["failed_tasks"] = con.execute("SELECT COUNT(*) FROM automation_tasks WHERE status='failed'").fetchone()[0]
    finally:
        con.close()
    return summary


def assistant_answer(question: str) -> str:
    q = question.strip().casefold()
    if any(x in q for x in ("اولویت", "پیگیری", "سرنخ", "olaviyat", "peygiri", "sarnakh")):
        leads = prioritize_leads(limit=5)
        if not leads:
            return "Hanooz sarnakhi baraye olaviyat bandi sabt nashode ast."
        lines = ["Sarnakh haye olaviyat dar:"]
        for x in leads:
            lines.append(f"#{x['id']} | emtiyaz {x['priority_score']} | sarnakh dar CRM")
        return "\n".join(lines)
    if any(x in q for x in ("صف", "وظیفه", "کارهای خودکار", "safe", "vazife", "karhaye khodkar")):
        rows = list_tasks(limit=15)
        return "\n".join([f"#{x['id']} {x['task_type']} | {x['status']} | talash {x['attempts']}" for x in rows]) or "Safe vazayef khali ast."
    if any(x in q for x in ("گزارش", "امروز", "خلاصه", "gozaresh", "emrooz", "kholase")):
        r = build_daily_summary()
        return (f"Kholase emrooz: agahi {r['ads']}, sarnakh {r['leads']}, sarnakh motabar {r['qualified_leads']}, "
                f"moshtari {r['customers']}, vazayefe moavagh {r['pending_tasks']}, failed {r['failed_tasks']}.")
    return "Mitavanam darbare olaviyat sarnakh ha, vaziyate safe vazayef ya gozareshe emrooz komak konam."


def main() -> None:
    parser = argparse.ArgumentParser(description="Automation va dastyar amlak")
    sub = parser.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("enqueue")
    add.add_argument("task", choices=sorted(TASK_TYPES))
    add.add_argument("--payload", default="{}")
    add.add_argument("--at")
    add.add_argument("--every", type=int)
    add.add_argument("--priority", type=int, default=50)
    sub.add_parser("run-once")
    sub.add_parser("pause")
    sub.add_parser("resume")
    sub.add_parser("list")
    sub.add_parser("prioritize")
    ask = sub.add_parser("ask"); ask.add_argument("question")
    sub.add_parser("daily-report")
    worker = sub.add_parser("worker"); worker.add_argument("--poll-seconds", type=float, default=5)
    sub.add_parser("schedule-daily")
    args = parser.parse_args()
    if args.cmd == "enqueue":
        print(f"vazife #{enqueue(args.task, json.loads(args.payload), due_at=args.at, recurring_minutes=args.every, priority=args.priority)} sabt shod.")
    elif args.cmd == "run-once":
        print("Yek vazife ejra shod." if run_once() else "Vazife amade vojood nadarad ya safe motavaqef ast.")
    elif args.cmd == "pause":
        set_paused(True); print("safe motavaqef shod.")
    elif args.cmd == "resume":
        set_paused(False); print("safe az sar gerefte shod.")
    elif args.cmd == "list":
        for x in list_tasks(): print(f"#{x['id']} {x['task_type']} | {x['status']} | {x['due_at']} | {x['last_error']}")
    elif args.cmd == "prioritize":
        for x in prioritize_leads(): print(f"#{x['id']} | {x['priority_score']} | {x['title']} | {x['next_action']}")
    elif args.cmd == "ask":
        print(assistant_answer(args.question))
    elif args.cmd == "schedule-daily":
        print("vazayefe roozane:", schedule_daily_jobs())
    elif args.cmd == "worker":
        main_worker_loop(args.poll_seconds)
    elif args.cmd == "daily-report":
        out = ROOT / "output" / f"daily-summary-{date.today().isoformat()}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(build_daily_summary(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
