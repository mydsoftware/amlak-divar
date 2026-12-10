# -*- coding: utf-8 -*-
import sqlite3
import tempfile
import unittest
from pathlib import Path

from campaign_engine import (
    campaign_metrics, create_campaign, list_campaigns, record_event,
    set_campaign_status, update_actual_cost,
)


class CampaignEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "crm.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_create_campaign_and_migrate_schema(self):
        campaign_id = create_campaign(
            "کمپین فروش آپارتمان", category="آپارتمان", city="دزفول",
            keywords="فروش, آپارتمان", target_audience="مالکان",
            budget=5000000, goal="جذب فایل", starts_at="2026-12-01",
            ends_at="2026-12-31", message_variants=["نسخه اول", "نسخه دوم"],
            db_path=self.db,
        )
        with sqlite3.connect(self.db) as con:
            columns = {row[1] for row in con.execute("PRAGMA table_info(campaigns)")}
        self.assertIn("message_variants", columns)
        self.assertEqual(list_campaigns(self.db)[0]["id"], campaign_id)

    def test_metrics_and_event_tracking(self):
        campaign_id = create_campaign("کمپین تست", db_path=self.db)
        with sqlite3.connect(self.db) as con:
            cur = con.execute(
                """INSERT INTO leads(campaign_id,ad_url,title,consent_status,stage)
                   VALUES(?,?,?,?,?)""",
                (campaign_id, "https://divar.ir/v/test123", "آپارتمان تست",
                 "رضایت ثبت‌شده", "مشتری"),
            )
            lead_id = cur.lastrowid
        record_event(campaign_id, "follow_up", lead_id=lead_id, db_path=self.db)
        record_event(campaign_id, "conversion", lead_id=lead_id, db_path=self.db)
        metrics = campaign_metrics(campaign_id, self.db)
        self.assertEqual(metrics["leads"], 1)
        self.assertEqual(metrics["qualified_leads"], 1)
        self.assertEqual(metrics["customers"], 1)
        self.assertEqual(metrics["followups"], 1)
        self.assertEqual(metrics["conversion_rate"], 100.0)

    def test_status_change(self):
        campaign_id = create_campaign("کمپین وضعیت", db_path=self.db)
        set_campaign_status(campaign_id, "paused", self.db)
        self.assertEqual(list_campaigns(self.db)[0]["status"], "paused")

    def test_reject_invalid_schedule_and_budget(self):
        with self.assertRaises(ValueError):
            create_campaign("تاریخ نامعتبر", starts_at="2026-12-31",
                            ends_at="2026-12-01", db_path=self.db)
        with self.assertRaises(ValueError):
            create_campaign("بودجه منفی", budget=-1, db_path=self.db)

    def test_actual_cost_can_be_set_and_incremented(self):
        campaign_id = create_campaign("کمپین هزینه", db_path=self.db)
        update_actual_cost(campaign_id, 120000, db_path=self.db)
        update_actual_cost(campaign_id, 30000, add=True, db_path=self.db)
        self.assertEqual(campaign_metrics(campaign_id, self.db)["actual_cost"], 150000)

    def test_event_cannot_reference_another_campaign_lead(self):
        first = create_campaign("اول", db_path=self.db)
        second = create_campaign("دوم", db_path=self.db)
        with sqlite3.connect(self.db) as con:
            cur = con.execute(
                "INSERT INTO leads(campaign_id,ad_url,title) VALUES(?,?,?)",
                (first, "https://divar.ir/v/another", "آگهی"),
            )
            lead_id = cur.lastrowid
        with self.assertRaises(ValueError):
            record_event(second, "follow_up", lead_id=lead_id, db_path=self.db)


if __name__ == "__main__":
    unittest.main()
