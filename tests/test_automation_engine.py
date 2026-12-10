# -*- coding: utf-8 -*-
import sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import automation_engine as engine

class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Path(self.temp.name)/"automation.sqlite3"
        self.crm=Path(self.temp.name)/"leads.sqlite3"
    def tearDown(self): self.temp.cleanup()

    def test_persistent_queue_and_priority_order(self):
        low=engine.enqueue("daily_report",db_path=self.db,priority=80)
        high=engine.enqueue("backup",db_path=self.db,priority=10)
        rows=engine.list_tasks(self.db)
        self.assertEqual([x["id"] for x in rows[:2]],[high,low])
        self.assertTrue(all(x["status"]=="queued" for x in rows[:2]))

    def test_pause_resume_is_persisted(self):
        engine.set_paused(True,self.db)
        self.assertTrue(engine.is_paused(self.db))
        engine.set_paused(False,self.db)
        self.assertFalse(engine.is_paused(self.db))

    def test_failed_task_retries_then_enters_failed_state(self):
        task_id=engine.enqueue("daily_report",db_path=self.db,max_attempts=1)
        with patch.object(engine,"execute_task",side_effect=RuntimeError("boom")):
            self.assertTrue(engine.run_once(self.db))
        task=next(x for x in engine.list_tasks(self.db) if x["id"]==task_id)
        self.assertEqual(task["status"],"failed")
        self.assertIn("boom",task["last_error"])

    def test_daily_schedule_is_idempotent_for_pending_jobs(self):
        first=engine.schedule_daily_jobs(self.db)
        second=engine.schedule_daily_jobs(self.db)
        self.assertEqual(len(first),5)
        self.assertEqual(second,[])

    def test_lead_priority_respects_consent_and_no_contact(self):
        with sqlite3.connect(self.crm) as con:
            con.execute("""CREATE TABLE leads(
              id INTEGER PRIMARY KEY, campaign_id INTEGER,title TEXT,category TEXT,city TEXT,
              ad_url TEXT,consent_status TEXT,stage TEXT,notes TEXT,created_at TEXT)""")
            con.execute("INSERT INTO leads VALUES(1,NULL,'درخواست تماس','آپارتمان','دزفول','https://divar.ir/a/1','درخواست تماس داده','جدید','','2026-12-10 10:00:00')")
            con.execute("INSERT INTO leads VALUES(2,NULL,'عدم رضایت','آپارتمان','دزفول','https://divar.ir/a/2','عدم رضایت','جدید','','2026-12-10 10:00:00')")
        rows=engine.prioritize_leads(self.crm)
        self.assertEqual(rows[0]["id"],1)
        no_consent=next(x for x in rows if x["id"]==2)
        self.assertIn("عدم تماس",no_consent["next_action"])
        self.assertLess(no_consent["priority_score"],rows[0]["priority_score"])

if __name__=="__main__": unittest.main()
