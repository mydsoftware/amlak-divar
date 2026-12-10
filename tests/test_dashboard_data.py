import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from dashboard_data import as_float, load_dashboard_data


class DashboardDataTests(unittest.TestCase):
    def test_persian_number_parsing(self):
        self.assertEqual(as_float("۱۲۳٬۴۵۶"), 123456.0)
        self.assertIsNone(as_float("نامشخص"))

    def test_read_only_dashboard_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "db.sqlite3"
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE listings (id INTEGER PRIMARY KEY, token TEXT, payload TEXT, saved_at TEXT)")
            conn.execute("CREATE TABLE market_snapshots (snapshot_date TEXT, category TEXT, neighborhood TEXT, sample_size INTEGER, median_price_per_meter REAL, mean_price_per_meter REAL, min_price_per_meter INTEGER, max_price_per_meter INTEGER)")
            payload = {
                "عنوان": "آپارتمان نمونه", "دسته": "آپارتمان", "محله": "بهاران",
                "قیمت_هر_متر": 25000000, "عرض_جغرافیایی": "۳۲.۳۸", "طول_جغرافیایی": "۴۸.۴۰",
                "لینک": "https://divar.ir/v/sample"
            }
            conn.execute("INSERT INTO listings(token,payload,saved_at) VALUES(?,?,?)",
                         ("sample", json.dumps(payload, ensure_ascii=False), "now"))
            conn.execute("INSERT INTO market_snapshots VALUES(?,?,?,?,?,?,?,?)",
                         ("2026-12-01", "آپارتمان", "بهاران", 1, 25000000, 25000000, 25000000, 25000000))
            conn.commit()
            conn.close()
            listings, snapshots = load_dashboard_data(path)
            self.assertEqual(len(listings), 1)
            self.assertEqual(listings[0]["latitude"], 32.38)
            self.assertEqual(listings[0]["longitude"], 48.40)
            self.assertEqual(len(snapshots), 1)
            self.assertEqual(snapshots[0]["median"], 25000000)


if __name__ == "__main__":
    unittest.main()
