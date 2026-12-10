import sqlite3
import unittest
from datetime import date

from market_analytics import build_market_report, ensure_schema


class MarketAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE listings (id INTEGER PRIMARY KEY, token TEXT, payload TEXT, saved_at TEXT)"
        )
        ensure_schema(self.conn)

    def tearDown(self):
        self.conn.close()

    def add_listing(self, token, category, neighborhood, price):
        import json
        payload = {
            "دسته": category, "محله": neighborhood, "قیمت_هر_متر": price,
            "متراژ": 100, "قیمت_کل": price * 100,
            "نوع_آگهی_دهنده": "شخصی", "موقعیت_تقریبی": "خیر",
        }
        self.conn.execute(
            "INSERT INTO listings(token,payload,saved_at) VALUES(?,?,?)",
            (token, json.dumps(payload, ensure_ascii=False), "now"),
        )
        self.conn.commit()

    def test_group_metrics_and_snapshot_persistence(self):
        for i, price in enumerate([10, 20, 30, 40]):
            self.add_listing(f"a{i}", "آپارتمان", "بهاران", price * 1_000_000)
        report = build_market_report(self.conn, date(2026, 12, 1))
        self.assertEqual(report["listing_count"], 4)
        self.assertEqual(report["group_count"], 1)
        group = report["groups"][0]
        self.assertEqual(group["sample_size"], 4)
        self.assertEqual(group["median_price_per_meter"], 25_000_000)
        self.assertIsNone(group["change_percent"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM market_snapshots").fetchone()[0], 1)

    def test_trend_compares_to_previous_snapshot(self):
        self.add_listing("a", "آپارتمان", "بهاران", 20_000_000)
        build_market_report(self.conn, date(2026, 12, 1))
        self.conn.execute("UPDATE listings SET payload=replace(payload,'20000000','24000000')")
        self.conn.commit()
        group = build_market_report(self.conn, date(2026, 12, 2))["groups"][0]
        self.assertEqual(group["previous_snapshot_date"], "2026-12-01")
        self.assertEqual(group["change_percent"], 20.0)


    def test_legacy_listings_are_backfilled_into_observations(self):
        self.add_listing("legacy-a", "آپارتمان", "بهاران", 30_000_000)
        # Re-running the schema migration must not duplicate the baseline row.
        ensure_schema(self.conn)
        ensure_schema(self.conn)
        rows = self.conn.execute(
            "SELECT token, payload FROM listing_observations WHERE token='legacy-a'"
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertIn("بهاران", rows[0]["payload"])

    def test_same_day_snapshot_is_upserted(self):
        self.add_listing("a", "زمین", "مرکز", 5_000_000)
        build_market_report(self.conn, date(2026, 12, 1))
        self.add_listing("b", "زمین", "مرکز", 7_000_000)
        build_market_report(self.conn, date(2026, 12, 1))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM market_snapshots").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT sample_size FROM market_snapshots").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
