"""Tests for the four learning levels (Levels 1 and 4 SQLite)."""
import importlib.util
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

LEVELS = Path(__file__).resolve().parents[1] / "levels"


def load(filename, name):
    spec = importlib.util.spec_from_file_location(name, LEVELS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


one = load("01-Beginner.py", "level_one")
four = load("04-Expert Sqlite.py", "level_four")


class LevelOneTests(unittest.TestCase):
    def test_rejects_bad_values(self):
        for parse, text in [(one.parse_qty, "ten"), (one.parse_qty, "-5"), (one.parse_price, "nan"), (one.parse_price, "-1")]:
            with self.assertRaises(ValueError):
                parse(text)

    def test_bad_input_is_asked_again_and_stock_is_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "inventory.json"
            answers = ["add", "Helmet", "ten", "-5", "10", "25", "exit"]
            with patch("builtins.input", side_effect=answers), patch("builtins.print"):
                one.inventory_engine(path)
            self.assertEqual(one.load_items(path), [{"name": "Helmet", "qty": 10, "price": 25.0}])


class LevelFourTests(unittest.TestCase):
    def setUp(self):
        self.db = four.connect(":memory:")
        four.add_item(self.db, "Helmet", 100, 25)

    def tearDown(self):
        self.db.close()

    def test_sale_is_recorded_and_cannot_oversell(self):
        four.sell(self.db, "helmet", 4)
        with self.assertRaises(ValueError):
            four.sell(self.db, "Helmet", 97)
        self.assertEqual(self.db.execute("SELECT qty FROM items").fetchone()[0], 96)
        self.assertEqual(self.db.execute("SELECT SUM(qty) FROM sales").fetchone()[0], 4)

    def test_forecast_follows_a_steady_trend(self):
        self.assertAlmostEqual(four.forecast([2, 4, 6, 8])["next_week"], 10)
        self.assertIsNone(four.forecast([2, 4, 6]))

    def test_weeks_without_sales_count_as_zero(self):
        four.sell(self.db, "Helmet", 3, date(2026, 1, 1))
        four.sell(self.db, "Helmet", 5, date(2026, 1, 15))
        self.assertEqual(four.weekly_units(self.db, 1, date(2026, 1, 21)), [3, 0, 5])


if __name__ == "__main__":
    unittest.main()
