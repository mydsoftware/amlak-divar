#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بررسی سلامت نصب و دسترسی‌های پایه نسخه Termux."""
from __future__ import annotations

import importlib
import os
import platform
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def main() -> int:
    print("Barresi salamate nasKhe Termux")
    print(f"Python: {sys.version.split()[0]} | Platform: {platform.platform()}")
    failures = []
    for module in ("requests", "jdatetime", "openpyxl", "numpy", "pandas"):
        try:
            loaded = importlib.import_module(module)
            print(f"[OK] {module} {getattr(loaded, '__version__', '')}")
        except Exception as exc:
            failures.append(f"{module}: {type(exc).__name__}: {exc}")
            print(f"[FAIL] {module}: {exc}")
    for path in (ROOT / "data", ROOT / "output", ROOT / "data" / "backup"):
        try:
            path.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path, prefix=".write-test-", delete=True):
                pass
            print(f"[OK] neveshtan dar {path.relative_to(ROOT)}")
        except OSError as exc:
            failures.append(f"{path}: {exc}")
            print(f"[FAIL] dastresi neveshtan dar {path}: {exc}")
    try:
        db = ROOT / "data" / ".termux-healthcheck.sqlite3"
        with sqlite3.connect(db) as con:
            con.execute("CREATE TABLE IF NOT EXISTS healthcheck (id INTEGER PRIMARY KEY)")
            con.execute("INSERT INTO healthcheck DEFAULT VALUES")
            con.execute("DELETE FROM healthcheck")
        db.unlink(missing_ok=True)
        print("[OK] SQLite")
    except Exception as exc:
        failures.append(f"SQLite: {exc}")
        print(f"[FAIL] SQLite: {exc}")
    if failures:
        print(f"\nNatije: {len(failures)} mored niazmand be eslah ast.")
        return 1
    print("\nNatije: pishniaz haye paye Termux amade hastand.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
