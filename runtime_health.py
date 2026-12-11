# -*- coding: utf-8 -*-
"""Read-only runtime diagnostics for the local mobile dashboard."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def _readonly_connection(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=3)


def build_health_status(db_path: str | Path,
                        automation_db_path: str | Path | None = None) -> dict[str, Any]:
    """Return safe operational metadata without creating or modifying databases."""
    ads_db = Path(db_path)
    automation_db = Path(automation_db_path) if automation_db_path else ads_db.parent / "automation.sqlite3"
    result: dict[str, Any] = {
        "status": "ok",
        "database": {"exists": ads_db.is_file(), "integrity": "not_checked", "listings": None},
        "automation": {
            "database_exists": automation_db.is_file(),
            "tasks": {"queued": 0, "running": 0, "completed": 0, "failed": 0},
            "last_finished_at": None,
        },
    }

    if not ads_db.is_file():
        result["status"] = "degraded"
    else:
        try:
            with closing(_readonly_connection(ads_db)) as con:
                check = con.execute("PRAGMA quick_check").fetchone()
                integrity = str(check[0]) if check else "unknown"
                result["database"]["integrity"] = integrity
                tables = {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                if "listings" in tables:
                    result["database"]["listings"] = int(
                        con.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
                    )
                else:
                    result["status"] = "degraded"
                if integrity != "ok":
                    result["status"] = "degraded"
        except (sqlite3.Error, OSError):
            result["database"]["integrity"] = "unavailable"
            result["status"] = "degraded"

    if automation_db.is_file():
        try:
            with closing(_readonly_connection(automation_db)) as con:
                tables = {row[0] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                if "automation_tasks" in tables:
                    rows = con.execute(
                        "SELECT status, COUNT(*) FROM automation_tasks GROUP BY status"
                    ).fetchall()
                    for status, count in rows:
                        if status in result["automation"]["tasks"]:
                            result["automation"]["tasks"][status] = int(count)
                    row = con.execute(
                        "SELECT MAX(finished_at) FROM automation_tasks"
                    ).fetchone()
                    result["automation"]["last_finished_at"] = row[0] if row else None
        except (sqlite3.Error, OSError):
            result["automation"]["database_error"] = True
            result["status"] = "degraded"

    return result
