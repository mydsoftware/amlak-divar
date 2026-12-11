# -*- coding: utf-8 -*-
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen

from mobile_dashboard import make_handler
from runtime_health import build_health_status
from http.server import ThreadingHTTPServer


class RuntimeHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ads_db = self.root / "amlak.sqlite3"
        self.automation_db = self.root / "automation.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_missing_databases_report_degraded_without_creating_files(self):
        result = build_health_status(self.ads_db, self.automation_db)
        self.assertEqual(result["status"], "degraded")
        self.assertFalse(self.ads_db.exists())
        self.assertFalse(self.automation_db.exists())
        self.assertIsNone(result["database"]["listings"])

    def test_reports_database_integrity_and_task_counts_read_only(self):
        with sqlite3.connect(self.ads_db) as con:
            con.execute("CREATE TABLE listings (id INTEGER PRIMARY KEY)")
            con.execute("INSERT INTO listings DEFAULT VALUES")
        with sqlite3.connect(self.automation_db) as con:
            con.execute("CREATE TABLE automation_tasks (status TEXT, finished_at TEXT)")
            con.executemany(
                "INSERT INTO automation_tasks(status, finished_at) VALUES(?, ?)",
                [("queued", None), ("running", None), ("failed", "2026-12-11T10:00:00+00:00")],
            )
        before_ads = self.ads_db.stat().st_mtime_ns
        before_auto = self.automation_db.stat().st_mtime_ns

        result = build_health_status(self.ads_db, self.automation_db)

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["database"]["integrity"], "ok")
        self.assertEqual(result["database"]["listings"], 1)
        self.assertEqual(result["automation"]["tasks"]["queued"], 1)
        self.assertEqual(result["automation"]["tasks"]["running"], 1)
        self.assertEqual(result["automation"]["tasks"]["failed"], 1)
        self.assertEqual(result["automation"]["last_finished_at"], "2026-12-11T10:00:00+00:00")
        self.assertEqual(self.ads_db.stat().st_mtime_ns, before_ads)
        self.assertEqual(self.automation_db.stat().st_mtime_ns, before_auto)

    def test_http_health_route_returns_json(self):
        with sqlite3.connect(self.ads_db) as con:
            con.execute("CREATE TABLE listings (id INTEGER PRIMARY KEY)")
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.ads_db))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/health", timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("application/json", response.headers.get("Content-Type", ""))
                payload = json.loads(response.read().decode("utf-8"))
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(payload["database"]["listings"], 0)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
