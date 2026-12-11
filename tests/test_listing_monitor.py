import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from listing_monitor import extract_listing_attributes, list_alerts, scan_database


class ListingMonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "ads.sqlite3"
        with sqlite3.connect(self.db) as con:
            con.execute("""CREATE TABLE listing_observations(
                id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT, observed_at TEXT,
                fingerprint TEXT, payload TEXT, UNIQUE(token,fingerprint))""")
            con.execute("CREATE TABLE listings(token TEXT PRIMARY KEY,payload TEXT,saved_at TEXT)")
            self.add_observation(con, "old", {"عنوان":"ملک قدیمی","قیمت_کل":"۱۰۰۰۰۰۰۰۰۰","قیمت_هر_متر":"۱۰۰۰۰۰۰۰"})
        self.assertTrue(scan_database(self.db)["baseline_initialized"])

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def add_observation(con, token, payload):
        raw = json.dumps(payload, ensure_ascii=False)
        con.execute("INSERT INTO listing_observations(token,observed_at,fingerprint,payload) VALUES(?,?,?,?)",
                    (token, "2026-12-11T10:00:00", raw + str(con.total_changes), raw))

    def test_new_listing_and_price_change_alerts_are_created_once(self):
        with sqlite3.connect(self.db) as con:
            self.add_observation(con, "new", {"عنوان":"آگهی تازه","قیمت_کل":"۲۰۰۰۰۰۰۰۰۰"})
            self.add_observation(con, "old", {"عنوان":"ملک قدیمی","قیمت_کل":"۸۰۰۰۰۰۰۰۰","قیمت_هر_متر":"۸۰۰۰۰۰۰"})
        result = scan_database(self.db)
        self.assertEqual(result["new_listings"], 1)
        self.assertEqual(result["price_changes"], 1)
        self.assertEqual(len(list_alerts(self.db)), 2)
        again = scan_database(self.db)
        self.assertEqual(again["alerts"], 0)
        self.assertEqual(len(list_alerts(self.db)), 2)

    def test_attribute_extraction_from_farsi_description(self):
        attrs = extract_listing_attributes({"عنوان":"آپارتمان ۱۲۰ متر ۲ خواب",
                                           "توضیحات":"ساخت ۱۳۹۸، قیمت کل ۲۵۰۰۰۰۰۰۰۰"})
        self.assertEqual(attrs["area"], 120)
        self.assertEqual(attrs["rooms"], 2)
        self.assertEqual(attrs["year"], 1398)
        self.assertEqual(attrs["total_price"], 2500000000)
        self.assertAlmostEqual(attrs["price_per_meter"], 2500000000 / 120)

    def test_identical_listing_records_raise_possible_duplicate_alert(self):
        payload = {"عنوان":"آپارتمان فروشی ۱۲۰ متری","دسته":"آپارتمان","محله":"بهاران",
                   "متراژ":"۱۲۰","قیمت_کل":"۲۴۰۰۰۰۰۰۰۰"}
        with sqlite3.connect(self.db) as con:
            con.execute("INSERT INTO listings VALUES(?,?,?)", ("dup-a", json.dumps(payload, ensure_ascii=False), "now"))
            con.execute("INSERT INTO listings VALUES(?,?,?)", ("dup-b", json.dumps(payload, ensure_ascii=False), "now"))
        result = scan_database(self.db)
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual(list_alerts(self.db)[0]["alert_type"], "possible_duplicate")

    def test_missing_database_is_safe(self):
        result = scan_database(Path(self.temp.name) / "missing.sqlite3")
        self.assertEqual(result["alerts"], 0)


if __name__ == "__main__":
    unittest.main()
