"""HTTP smoke tests for the mobile dashboard used by the Termux package."""
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from mobile_dashboard import make_handler


class MobileDashboardSmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "not-created.sqlite3"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.db))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def get(self, path):
        with urlopen(self.base + path, timeout=5) as response:
            return response.status, response.headers, response.read()

    def test_dashboard_map_alerts_and_csv_routes(self):
        for path in ("/", "/map", "/alerts"):
            with self.subTest(path=path):
                status, headers, body = self.get(path)
                self.assertEqual(status, 200)
                self.assertIn("text/html", headers.get("Content-Type", ""))
                self.assertTrue(body)

        status, headers, body = self.get("/export.csv")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers.get("Content-Type", ""))
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"title,category", body)

    def test_unknown_route_returns_404(self):
        with self.assertRaises(HTTPError) as caught:
            urlopen(self.base + "/missing", timeout=5)
        self.assertEqual(caught.exception.code, 404)

    def test_dashboard_does_not_create_or_mutate_database(self):
        self.get("/")
        self.get("/map")
        self.get("/alerts")
        self.get("/export.csv")
        self.assertFalse(self.db.exists())


if __name__ == "__main__":
    unittest.main()
