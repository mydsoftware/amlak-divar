#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ساخت گزارش تحلیل بازار از پایگاه داده موجود."""
import argparse
from datetime import date
from pathlib import Path

from market_analytics import build_market_report, export_market_report, open_database


def main() -> None:
    parser = argparse.ArgumentParser(description="gozareshe amari bazare agahi haye amlak")
    parser.add_argument("--db", type=Path, default=Path("data/amlak.sqlite3"))
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(),
                        help="tarikhe snapshot be format miladi YYYY-MM-DD")
    args = parser.parse_args()
    with open_database(args.db) as conn:
        report = build_market_report(conn, args.date, persist=True)
        json_path, csv_path = export_market_report(report)
    print(f"tedade agahi haye daraye gheymate metri: {report['listing_count']}")
    print(f"tedade group haye daste/mahalle: {report['group_count']}")
    print(f"gozaresh JSON: {json_path}")
    print(f"gozaresh CSV: {csv_path}")


if __name__ == "__main__":
    main()
