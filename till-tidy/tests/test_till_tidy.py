"""Tests for till_tidy. Run: python3 -m unittest discover -s tests"""
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import till_tidy as tt  # noqa: E402


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class CleanNameTest(unittest.TestCase):
    def test_strips_bracketed_service_marks(self):
        self.assertEqual(tt.clean_name("Cinnamon Bun (Eat In)(Hot)"), "Cinnamon Bun")
        self.assertEqual(tt.clean_name("Cinnamon Bun (Take Out)(Cold)"), "Cinnamon Bun")
        self.assertEqual(tt.clean_name("Sausage Roll [Takeaway]"), "Sausage Roll")

    def test_strips_trailing_dash_and_pipe_marks(self):
        self.assertEqual(tt.clean_name("Croissant - Eat In"), "Croissant")
        self.assertEqual(tt.clean_name("Croissant | to go"), "Croissant")
        self.assertEqual(tt.clean_name("Flat White - Dine-in"), "Flat White")

    def test_strips_marks_in_the_middle(self):
        self.assertEqual(tt.clean_name("Brunch Bun (Eat In)(Hot) — Bacon"), "Brunch Bun — Bacon")
        self.assertEqual(tt.clean_name("Brunch Bun (Take Out)(Hot) — Bacon"), "Brunch Bun — Bacon")

    def test_strips_square_copy_suffix(self):
        self.assertEqual(tt.clean_name("Festive Toastie (Eat In)(Hot) Copy"), "Festive Toastie")
        self.assertEqual(tt.clean_name("Seasonal Special (Take Out) Copy 2"), "Seasonal Special")

    def test_strips_long_dash_service_tail(self):
        self.assertEqual(tt.clean_name("Sausage Roll — Takeaway"), "Sausage Roll")
        self.assertEqual(tt.clean_name("Sausage Roll – Eat In"), "Sausage Roll")

    def test_keeps_real_product_words(self):
        self.assertEqual(tt.clean_name("Hot Cross Bun"), "Hot Cross Bun")
        self.assertEqual(tt.clean_name("Chocolate Brownie (Gluten Free)"), "Chocolate Brownie (Gluten Free)")
        self.assertEqual(tt.clean_name("Toasted Teacake (Eat In)"), "Toasted Teacake")

    def test_product_key_ignores_case_and_punctuation(self):
        self.assertEqual(tt.product_key("Pain au Chocolat"), tt.product_key("pain  au chocolat."))
        self.assertNotEqual(tt.product_key("Pain au Chocolat"), tt.product_key("Pain aux Raisins"))


class DetectColumnsTest(unittest.TestCase):
    def test_square_items_detail_headers(self):
        cols = tt.detect_columns(["Date", "Time", "Time Zone", "Category", "Item", "Qty",
                                  "Price Point Name", "Gross Sales", "Location", "Dining Option"])
        self.assertEqual(cols["item"], "Item")
        self.assertEqual(cols["qty"], "Qty")
        self.assertEqual(cols["variation"], "Price Point Name")
        self.assertEqual(cols["date"], "Date")
        self.assertEqual(cols["time"], "Time")
        self.assertEqual(cols["location"], "Location")
        self.assertEqual(cols["sales"], "Gross Sales")
        self.assertEqual(cols["dining"], "Dining Option")

    def test_item_sales_summary_headers(self):
        cols = tt.detect_columns(["Item Name", "Item Variation", "SKU", "Category", "Items Sold",
                                  "Gross Sales", "Items Refunded", "Net Sales"])
        self.assertEqual(cols["item"], "Item Name")
        self.assertEqual(cols["qty"], "Items Sold")
        self.assertEqual(cols["refunded"], "Items Refunded")
        self.assertEqual(cols["sales"], "Net Sales")
        self.assertIsNone(cols["date"])

    def test_missing_item_column_raises(self):
        with self.assertRaises(tt.TillTidyError):
            tt.detect_columns(["Date", "Qty"])


class ParsingTest(unittest.TestCase):
    def test_money(self):
        self.assertEqual(tt.parse_number("£1,234.50"), 1234.5)
        self.assertEqual(tt.parse_number("-£3.20"), -3.2)
        self.assertEqual(tt.parse_number(""), 0.0)

    def test_dates_uk_by_default(self):
        self.assertEqual(tt.parse_date("30/11/2026"), "2026-11-30")
        self.assertEqual(tt.parse_date("2026-11-30"), "2026-11-30")
        self.assertEqual(tt.parse_date("01/12/2026"), "2026-12-01")
        self.assertEqual(tt.parse_date("12/01/2026", us_dates=True), "2026-12-01")

    def test_hour(self):
        self.assertEqual(tt.parse_hour("07:45:10"), 7)
        self.assertEqual(tt.parse_hour("1:05 PM"), 13)
        self.assertIsNone(tt.parse_hour(""))


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def run_tidy(self, rows, header=None, extra_args=()):
        header = header or ["Date", "Time", "Location", "Item", "Price Point Name", "Qty", "Gross Sales", "Dining Option"]
        src = os.path.join(self.dir, "items.csv")
        write_csv(src, header, rows)
        out = os.path.join(self.dir, "out")
        report = tt.main([src, "--out", out, *extra_args])
        return out, report

    def test_merges_vat_variants_and_dining_options(self):
        rows = [
            ["2026-11-24", "08:10:00", "High St", "Cinnamon Bun (Eat In)(Hot)", "Regular", "2", "£7.00", "For Here"],
            ["2026-11-24", "08:40:00", "High St", "Cinnamon Bun (Take Out)(Cold)", "Regular", "3", "£9.00", "To Go"],
            ["2026-11-24", "09:05:00", "High St", "Cinnamon Bun", "Eat In", "1", "£3.50", "For Here"],
            ["2026-11-24", "09:30:00", "Market Sq", "Croissant - Take Away", "", "4", "£8.40", ""],
        ]
        out, report = self.run_tidy(rows)
        self.assertEqual(report["till_items"], 4)
        self.assertEqual(report["products"], 2)

        products = {r["product"]: r for r in read_csv(os.path.join(out, "products.csv"))}
        self.assertEqual(float(products["Cinnamon Bun"]["units"]), 6)
        self.assertEqual(int(products["Cinnamon Bun"]["till_items"]), 3)

        daily = read_csv(os.path.join(out, "sales_by_day.csv"))
        bun = [r for r in daily if r["product"] == "Cinnamon Bun"]
        self.assertEqual(len(bun), 1)
        self.assertEqual(bun[0]["location"], "High St")
        self.assertEqual(bun[0]["weekday"], "Tue")
        self.assertEqual(float(bun[0]["units"]), 6)
        self.assertEqual(float(bun[0]["sales"]), 19.5)
        self.assertEqual(bun[0]["last_sale"], "09:05")

        hourly = read_csv(os.path.join(out, "sales_by_hour.csv"))
        self.assertEqual({r["hour"] for r in hourly if r["product"] == "Cinnamon Bun"}, {"8", "9"})

        by_shop = {(r["location"], r["product"]): r for r in read_csv(os.path.join(out, "sales_by_shop.csv"))}
        self.assertEqual(float(by_shop[("High St", "Cinnamon Bun")]["units"]), 6)
        self.assertEqual(float(by_shop[("Market Sq", "Croissant")]["units"]), 4)
        self.assertEqual(report["date_from"], "2026-11-24")
        self.assertEqual(report["date_to"], "2026-11-24")

        products_text = open(os.path.join(out, "products.csv"), encoding="utf-8").read()
        self.assertNotIn("[Regular]", products_text)

    def test_real_variation_kept_in_product_name(self):
        rows = [
            ["2026-11-24", "08:10", "High St", "Sourdough", "Large", "1", "£5", ""],
            ["2026-11-24", "08:11", "High St", "Sourdough", "Small", "1", "£3", ""],
            ["2026-11-24", "08:12", "High St", "Sourdough (Take Out)", "Large", "1", "£5", ""],
        ]
        _, report = self.run_tidy(rows)
        self.assertEqual(report["products"], 2)

    def test_near_duplicates_suggested_not_merged(self):
        rows = [
            ["2026-11-24", "08:10", "High St", "Pain au Chocolat", "", "1", "£3", ""],
            ["2026-11-24", "08:11", "High St", "Pain Au Chocolate", "", "1", "£3", ""],
        ]
        out, report = self.run_tidy(rows)
        self.assertEqual(report["products"], 2)
        review = read_csv(os.path.join(out, "review.csv"))
        self.assertEqual(len(review), 1)
        self.assertEqual(review[0]["units_a"], "1")

    def test_manual_map_overrides(self):
        rows = [
            ["2026-11-24", "08:10", "High St", "Pain au Chocolat", "", "1", "£3", ""],
            ["2026-11-24", "08:11", "High St", "PAC", "", "2", "£6", ""],
        ]
        mp = os.path.join(self.dir, "map.csv")
        write_csv(mp, ["till_name", "product"], [["PAC", "Pain au Chocolat"]])
        out, report = self.run_tidy(rows, extra_args=["--map", mp])
        self.assertEqual(report["products"], 1)
        mapping = read_csv(os.path.join(out, "mapping.csv"))
        self.assertIn("manual", {r["rule"] for r in mapping})

    def test_flags_nameless_till_items(self):
        rows = [
            ["2026-11-24", "08:10", "High St", "item", "", "3", "£9", ""],
            ["2026-11-24", "08:11", "High St", "Custom Amount", "", "1", "£2", ""],
            ["2026-11-24", "08:12", "High St", "Croissant", "", "1", "£2", ""],
        ]
        _, report = self.run_tidy(rows)
        self.assertEqual(sorted(report["nameless"]), ["Custom Amount", "item"])

    def test_summary_export_without_dates(self):
        header = ["Item Name", "Item Variation", "Items Sold", "Items Refunded", "Net Sales"]
        rows = [
            ["Sausage Roll (Eat In)(Hot)", "Regular", "10", "1", "£30.00"],
            ["Sausage Roll (Take Out)(Cold)", "Regular", "20", "0", "£50.00"],
        ]
        out, report = self.run_tidy(rows, header=header)
        self.assertEqual(report["products"], 1)
        products = read_csv(os.path.join(out, "products.csv"))
        self.assertEqual(float(products[0]["units"]), 29)
        self.assertFalse(os.path.exists(os.path.join(out, "sales_by_day.csv")))


if __name__ == "__main__":
    unittest.main()
