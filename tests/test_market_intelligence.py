import json, sqlite3, tempfile, unittest
from pathlib import Path
from market_intelligence import analyze_opportunities, match_buyer_needs, load_listings, build_intelligence_report

def row(token, price, neighborhood="بهاران", area=100, total=None, rooms=2, year=1400):
    return {"token":token,"title":f"ملک {token}","category":"آپارتمان","neighborhood":neighborhood,
      "area":area,"total_price":total if total is not None else price*area,"price_per_meter":price,
      "rooms":rooms,"year":year,"seller_type":"شخصی","published_at":"","saved_at":"",
      "url":f"https://divar.ir/v/{token}","description":"","approximate_location":"خیر"}

class MarketIntelligenceTests(unittest.TestCase):
    def test_detects_discount_with_sufficient_local_comparables(self):
        rows=[row(str(i),30_000_000) for i in range(5)]+[row("deal",24_000_000)]
        result=analyze_opportunities(rows)
        self.assertEqual(len(result["opportunities"]),1)
        self.assertEqual(result["opportunities"][0]["discount_percent"],20.0)
        self.assertEqual(result["opportunities"][0]["confidence"],"متوسط")

    def test_category_fallback_has_limited_confidence(self):
        rows=[row(str(i),30_000_000,"مرکز") for i in range(5)]+[row("deal",24_000_000,"بهاران")]
        result=analyze_opportunities(rows)
        self.assertEqual(result["opportunities"][0]["reference_type"],"کل دسته")
        self.assertEqual(result["opportunities"][0]["confidence"],"محدود")

    def test_insufficient_reference_never_claims_opportunity(self):
        result=analyze_opportunities([row("a",20_000_000),row("b",15_000_000)])
        self.assertEqual(result["opportunity_count"],0)
        self.assertEqual(result["insufficient_reference_count"],2)

    def test_buyer_matching_applies_all_hard_constraints(self):
        rows=[row("yes",25_000_000,area=110,total=2_500_000_000,rooms=3,year=1401),
              row("budget",25_000_000,area=110,total=3_500_000_000,rooms=3,year=1401),
              row("area",25_000_000,area=70,total=1_800_000_000,rooms=2,year=1401)]
        need={"category":"آپارتمان","neighborhoods":["بهاران"],"budget_max":3_000_000_000,
              "area_min":100,"rooms":3,"year_min":1400}
        self.assertEqual([x["token"] for x in match_buyer_needs(rows,need)],["yes"])

    def test_persian_sqlite_payload_and_read_only_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"ads.sqlite3"; con=sqlite3.connect(db)
            con.execute("CREATE TABLE listings(id INTEGER PRIMARY KEY,token TEXT,payload TEXT,saved_at TEXT)")
            payload={"عنوان":"آپارتمان نمونه","دسته":"آپارتمان","محله":"بهاران","متراژ":"۱۰۰",
              "قیمت_کل":"۲٬۵۰۰٬۰۰۰٬۰۰۰","قیمت_هر_متر":"۲۵٬۰۰۰٬۰۰۰","تعداد_اتاق":"۳",
              "سال_ساخت":"۱۴۰۰","لینک":"https://divar.ir/v/x"}
            con.execute("INSERT INTO listings(token,payload,saved_at) VALUES(?,?,?)",
                        ("x",json.dumps(payload,ensure_ascii=False),"2026-12-10")); con.commit(); con.close()
            loaded=load_listings(db)
            self.assertEqual(loaded[0]["area"],100)
            self.assertEqual(loaded[0]["price_per_meter"],25_000_000)
            self.assertEqual(loaded[0]["rooms"],3)
            self.assertEqual(build_intelligence_report(db)["listing_count"],1)

if __name__=="__main__": unittest.main()
