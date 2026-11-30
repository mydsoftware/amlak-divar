# -*- coding: utf-8 -*-
"""آزمون‌های پایه بدون نیاز به پنجره گرافیکی."""
import ast
from pathlib import Path
import unittest
import sys

APP_DIR = Path(__file__).resolve().parents[1]
APP = APP_DIR / "app.py"
sys.path.insert(0, str(APP_DIR))
from helpers import build_divar_search_url, is_valid_divar_ad_url

class SmokeTests(unittest.TestCase):
    def test_app_syntax(self):
        ast.parse(APP.read_text(encoding="utf-8"))

    def test_persian_dezful_city_maps_to_correct_divar_slug(self):
        self.assertEqual(
            build_divar_search_url("دزفول", "آپارتمان"),
            "https://divar.ir/s/dezful?q=%D8%A2%D9%BE%D8%A7%D8%B1%D8%AA%D9%85%D8%A7%D9%86",
        )

    def test_unknown_persian_city_is_not_silently_replaced(self):
        with self.assertRaises(ValueError):
            build_divar_search_url("شهر ناشناخته")

    def test_accepts_real_divar_ad_url(self):
        self.assertTrue(is_valid_divar_ad_url("https://divar.ir/v/abc123"))

    def test_rejects_lookalike_host(self):
        self.assertFalse(is_valid_divar_ad_url("https://divar.ir.evil.example/v/abc"))

    def test_rejects_non_https_and_non_ad_urls(self):
        self.assertFalse(is_valid_divar_ad_url("http://divar.ir/v/abc"))
        self.assertFalse(is_valid_divar_ad_url("https://divar.ir/s/dezful"))

    def test_rejects_credentials_and_unexpected_ports(self):
        self.assertFalse(is_valid_divar_ad_url("https://divar.ir@evil.example/v/abc"))
        self.assertFalse(is_valid_divar_ad_url("https://divar.ir:8443/v/abc"))

    def test_database_schema_contains_campaigns_and_leads(self):
        source = APP.read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS campaigns", source)
        self.assertIn("CREATE TABLE IF NOT EXISTS leads", source)
        self.assertIn("UNIQUE", source)

if __name__ == "__main__":
    unittest.main()
