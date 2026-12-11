import unittest

from dashboard_insights import build_dashboard_insights


class DashboardInsightsTests(unittest.TestCase):
    def make_rows(self, prices):
        return [{
            "token": str(i), "title": "ملک نمونه", "category": "آپارتمان",
            "neighborhood": "بهاران", "price_per_meter": price,
            "area": 100, "total_price": (float(str(price).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))) * 100) if price not in (None, "") else None, "url": "https://divar.ir/v/" + str(i),
        } for i, price in enumerate(prices)]

    def test_group_metrics_and_discount_opportunity(self):
        rows = self.make_rows([100, 100, 100, 100, 70])
        result = build_dashboard_insights(rows, min_samples=5, discount_threshold=10)
        self.assertEqual(result["priced_count"], 5)
        self.assertEqual(result["groups"][0]["median_price_per_meter"], 100)
        self.assertEqual(len(result["opportunities"]), 1)
        self.assertEqual(result["opportunities"][0]["discount_percent"], 30.0)

    def test_insufficient_samples_do_not_claim_local_opportunity(self):
        rows = self.make_rows([100, 70])
        result = build_dashboard_insights(rows, min_samples=5)
        self.assertEqual(result["opportunities"], [])
        self.assertEqual(result["data_quality"]["insufficient_reference_count"], 2)

    def test_history_trend(self):
        rows = self.make_rows([100, 100])
        snapshots = [
            {"date": "2026-12-01", "category": "آپارتمان", "neighborhood": "بهاران", "median": 100},
            {"date": "2026-12-02", "category": "آپارتمان", "neighborhood": "بهاران", "median": 120},
        ]
        result = build_dashboard_insights(rows, snapshots)
        self.assertEqual(result["trends"][0]["change_percent"], 20.0)

    def test_persian_digits_and_invalid_rows(self):
        rows = self.make_rows(["۱۰۰", None, "۰"])
        result = build_dashboard_insights(rows)
        self.assertEqual(result["priced_count"], 1)
        self.assertEqual(result["data_quality"]["missing_price_per_meter"], 2)


if __name__ == "__main__":
    unittest.main()
