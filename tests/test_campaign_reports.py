# -*- coding: utf-8 -*-
import sqlite3
import tempfile
import unittest
from pathlib import Path

from campaign_engine import create_campaign, record_event, connect
from campaign_reports import build_report, write_excel, write_html


class CampaignReportsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.crm = self.root / "crm.sqlite3"
        self.listings = self.root / "listings.sqlite3"
        self.output = self.root / "output"

    def tearDown(self):
        self.temp.cleanup()

    def test_summary_and_periodic_metrics(self):
        campaign_id = create_campaign("کمپین گزارش", db_path=self.crm)
        with connect(self.crm) as con:
            cur = con.execute(
                """INSERT INTO leads(campaign_id,ad_url,title,consent_status,stage,created_at)
                   VALUES(?,?,?,?,?,?)""",
                (campaign_id, "https://divar.ir/v/report1", "فایل نمونه",
                 "درخواست تماس داده", "مشتری", "2026-12-10 10:00:00"),
            )
            lead_id = cur.lastrowid
        record_event(campaign_id, "follow_up", lead_id=lead_id, db_path=self.crm)
        record_event(campaign_id, "conversion", lead_id=lead_id, db_path=self.crm)
        with sqlite3.connect(self.listings) as con:
            con.execute("CREATE TABLE listings(id INTEGER PRIMARY KEY)")
            con.execute("INSERT INTO listings DEFAULT VALUES")

        report = build_report(
            self.crm, self.listings, period="daily",
            start="2026-12-01", end="2026-12-31",
        )
        self.assertEqual(report["summary"]["ads"], 1)
        self.assertEqual(report["summary"]["leads"], 1)
        self.assertEqual(report["summary"]["qualified_leads"], 1)
        self.assertEqual(report["summary"]["new_customers"], 1)
        self.assertEqual(report["summary"]["conversion_rate"], 100.0)
        self.assertEqual(report["timeline"][0]["period"], "2026-12-10")

    def test_exports_excel_and_printable_html(self):
        campaign_id = create_campaign("کمپین خروجی", db_path=self.crm)
        record_event(campaign_id, "variant", details="نسخه A", db_path=self.crm)
        report = build_report(self.crm, self.listings)
        xlsx = write_excel(report, self.output / "report.xlsx")
        html_file = write_html(report, self.output / "report.html")
        self.assertTrue(xlsx.exists())
        self.assertIn("چاپ / ذخیره PDF", html_file.read_text(encoding="utf-8"))
        self.assertIn("نسخه A", html_file.read_text(encoding="utf-8"))

    def test_conversion_summary_includes_customer_stage_across_campaigns(self):
        first = create_campaign("کمپین دارای رویداد", db_path=self.crm)
        second = create_campaign("کمپین مشتری", db_path=self.crm)
        with connect(self.crm) as con:
            con.execute(
                "INSERT INTO leads(campaign_id,ad_url,title,consent_status,stage) VALUES(?,?,?,?,?)",
                (first, "https://divar.ir/v/conv1", "مشتری اول", "رضایت ثبت‌شده", "مشتری"),
            )
            con.execute(
                "INSERT INTO leads(campaign_id,ad_url,title,consent_status,stage) VALUES(?,?,?,?,?)",
                (second, "https://divar.ir/v/conv2", "مشتری دوم", "رضایت ثبت‌شده", "مشتری"),
            )
        record_event(first, "conversion", db_path=self.crm)
        report = build_report(self.crm, self.listings)
        self.assertEqual(report["summary"]["conversions"], 2)

    def test_monthly_bucket(self):
        campaign_id = create_campaign("کمپین ماهانه", db_path=self.crm)
        with connect(self.crm) as con:
            con.execute(
                """INSERT INTO leads(campaign_id,ad_url,title,created_at)
                   VALUES(?,?,?,?)""",
                (campaign_id, "https://divar.ir/v/month1", "آگهی", "2026-11-08 09:00:00"),
            )
        report = build_report(self.crm, self.listings, period="monthly")
        self.assertEqual(report["timeline"][0]["period"], "2026-11")


if __name__ == "__main__":
    unittest.main()
