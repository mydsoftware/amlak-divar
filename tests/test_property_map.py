import unittest
from property_map import build_map_html


class PropertyMapTests(unittest.TestCase):
    def test_map_renders_exact_and_approximate_points_and_filters(self):
        html = build_map_html([
            {"token":"a","title":"ملک دقیق","category":"آپارتمان","neighborhood":"بهاران",
             "latitude":32.38,"longitude":48.40,"approximate":"خیر","url":"https://divar.ir/v/a"},
            {"token":"b","title":"ملک تقریبی","category":"زمین","neighborhood":"فرهنگ شهر",
             "latitude":32.39,"longitude":48.41,"approximate":"بله"},
        ])
        self.assertIn("ملک دقیق", html)
        self.assertIn("ملک تقریبی", html)
        self.assertIn("موقعیت تقریبی", html)
        self.assertIn("بهاران", html)
        self.assertIn("نمایش تراکم", html)

    def test_invalid_coordinates_are_omitted_and_payload_is_escaped(self):
        html = build_map_html([
            {"title":"<script>alert(1)</script>","latitude":999,"longitude":48},
            {"title":"<img src=x>","latitude":32.38,"longitude":48.4},
        ])
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("\\u003cimg", html)
        self.assertNotIn('"lat":999', html)

    def test_geojson_boundary_is_embedded(self):
        geo = {"type":"FeatureCollection","features":[{"type":"Feature","properties":{},
               "geometry":{"type":"Point","coordinates":[48.4,32.3]}}]}
        html = build_map_html([], geo)
        self.assertIn("FeatureCollection", html)


if __name__ == "__main__":
    unittest.main()
