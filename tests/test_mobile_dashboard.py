# -*- coding: utf-8 -*-
import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from mobile_dashboard import build_alerts_html, build_csv, build_html, build_map_page


class MobileDashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "sample.sqlite3"
        with sqlite3.connect(self.db) as conn:
            conn.execute("""
                CREATE TABLE listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    token TEXT NOT NULL UNIQUE,
                    payload TEXT NOT NULL,
                    saved_at TEXT NOT NULL
                )
            """)
            conn.execute(
                "INSERT INTO listings(token,payload,saved_at) VALUES(?,?,?)",
                ("abc123", '{"عنوان":"آپارتمان نمونه","دسته":"آپارتمان","محله":"فرهنگ شهر","متراژ":"۱۲۰","قیمت_کل":"۱۲۰۰۰۰۰۰۰۰۰","قیمت_هر_متر":"۱۰۰۰۰۰۰۰۰","لینک":"https://divar.ir/v/abc123"}', "2026-12-10"),
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_html_contains_listing_and_kpis(self):
        page = build_html(self.db)
        self.assertIn("آپارتمان نمونه", page)
        self.assertIn("فرهنگ شهر", page)
        self.assertIn("1", page)

    def test_html_escapes_untrusted_title(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE listings SET payload=?", ('{"عنوان":"<script>alert(1)</script>"}',))
        page = build_html(self.db)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_map_and_alert_pages_are_available(self):
        self.assertIn('نقشه هوشمند املاک', build_map_page(self.db))
        self.assertIn('هشدارهای پایش آگهی‌ها', build_alerts_html(self.db))

    def test_csv_has_bom_and_listing(self):
        content = build_csv(self.db)
        self.assertTrue(content.startswith(bytes([239, 187, 191])))
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        self.assertEqual(rows[0]["title"], "آپارتمان نمونه")


if __name__ == "__main__":
    unittest.main()
