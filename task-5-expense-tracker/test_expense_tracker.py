"""
Tests for the Expense Tracker data layer.

Run with:  py -m unittest -v
Each test uses a temporary in-memory database, so your real data is never touched.
"""

import csv
import os
import tempfile
import unittest
from datetime import date, timedelta

from expense_db import (
    DEFAULT_CATEGORIES,
    ExpenseError,
    ExpenseTracker,
    format_money,
    month_label,
    parse_amount,
    parse_date,
    previous_month,
)
from sample_data import load_sample_data

TODAY = date.today()
THIS_MONTH = TODAY.strftime("%Y-%m")
LAST_MONTH = previous_month(THIS_MONTH)


def day_in(month, day):
    """A date string inside the given month, never in the future."""
    value = f"{month}-{day:02d}"
    return min(value, TODAY.isoformat())


class TrackerTestCase(unittest.TestCase):
    def setUp(self):
        self.tracker = ExpenseTracker(":memory:")

    def tearDown(self):
        self.tracker.close()


class TestHelpers(unittest.TestCase):
    def test_format_money(self):
        self.assertEqual(format_money(1500), "UGX 1,500")
        self.assertEqual(format_money(1234.5), "UGX 1,234.50")

    def test_parse_amount_accepts_commas_and_currency(self):
        self.assertEqual(parse_amount("15,000"), 15000)
        self.assertEqual(parse_amount(" UGX 2500 "), 2500)

    def test_parse_amount_rejects_bad_values(self):
        for value in ["abc", "", "0", "-50", "nan", "inf", "2000000000"]:
            with self.subTest(value=value):
                with self.assertRaises(ExpenseError):
                    parse_amount(value)

    def test_parse_date(self):
        self.assertEqual(parse_date("2026-01-05"), "2026-01-05")
        for value in ["05/01/2026", "2026-13-01", "yesterday", ""]:
            with self.subTest(value=value):
                with self.assertRaises(ExpenseError):
                    parse_date(value)

    def test_future_dates_are_rejected(self):
        tomorrow = (TODAY + timedelta(days=1)).isoformat()
        with self.assertRaisesRegex(ExpenseError, "future"):
            parse_date(tomorrow)

    def test_month_helpers(self):
        self.assertEqual(month_label("2026-11"), "November 2026")
        self.assertEqual(previous_month("2026-11"), "2026-10")
        self.assertEqual(previous_month("2026-01"), "2025-12")


class TestCategories(TrackerTestCase):
    def test_default_categories_are_created(self):
        self.assertEqual(sorted(self.tracker.categories()), sorted(DEFAULT_CATEGORIES))
        self.assertEqual(self.tracker.categories()[-1], "Other")

    def test_add_category(self):
        self.tracker.add_category("  Church   & Giving ")
        self.assertIn("Church & Giving", self.tracker.categories())

    def test_duplicate_category_is_rejected_ignoring_case(self):
        with self.assertRaisesRegex(ExpenseError, "already exists"):
            self.tracker.add_category("food")

    def test_empty_or_long_category_name_is_rejected(self):
        for name in ["", "   ", "x" * 31]:
            with self.subTest(name=name):
                with self.assertRaises(ExpenseError):
                    self.tracker.add_category(name)

    def test_rename_category_keeps_expenses(self):
        self.tracker.add_expense(5000, "Transport", "Boda", TODAY.isoformat())
        self.tracker.rename_category("Transport", "Travel")
        self.assertEqual(self.tracker.expenses()[0]["category"], "Travel")
        self.assertNotIn("Transport", self.tracker.categories())

    def test_delete_category_moves_expenses_to_other(self):
        self.tracker.add_expense(5000, "Transport", "Boda", TODAY.isoformat())
        moved = self.tracker.delete_category("Transport")
        self.assertEqual(moved, 1)
        self.assertEqual(self.tracker.expenses()[0]["category"], "Other")
        self.assertNotIn("Transport", self.tracker.categories())

    def test_other_category_is_protected(self):
        for name in ["Other", "other"]:
            with self.subTest(name=name):
                with self.assertRaises(ExpenseError):
                    self.tracker.delete_category(name)
                with self.assertRaises(ExpenseError):
                    self.tracker.rename_category(name, "Misc")

    def test_category_usage_counts(self):
        self.tracker.add_expense(1000, "Food", "", TODAY.isoformat())
        self.tracker.add_expense(2000, "Food", "", TODAY.isoformat())
        usage = self.tracker.category_usage()
        self.assertEqual(usage["Food"], 2)
        self.assertEqual(usage["Rent"], 0)


class TestExpenses(TrackerTestCase):
    def test_add_and_get_expense(self):
        expense_id = self.tracker.add_expense("12,500", "Food", "Lunch", TODAY.isoformat())
        expense = self.tracker.get_expense(expense_id)
        self.assertEqual(expense["amount"], 12500)
        self.assertEqual(expense["category"], "Food")
        self.assertEqual(expense["description"], "Lunch")
        self.assertEqual(expense["spent_on"], TODAY.isoformat())

    def test_date_defaults_to_today(self):
        expense_id = self.tracker.add_expense(1000, "Food")
        self.assertEqual(self.tracker.get_expense(expense_id)["spent_on"], TODAY.isoformat())

    def test_invalid_expenses_are_rejected(self):
        cases = [
            ("abc", "Food", "", TODAY.isoformat()),
            (-5, "Food", "", TODAY.isoformat()),
            (100, "Not a category", "", TODAY.isoformat()),
            (100, "Food", "x" * 101, TODAY.isoformat()),
            (100, "Food", "", "26/11/2026"),
        ]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(ExpenseError):
                    self.tracker.add_expense(*case)
        self.assertEqual(self.tracker.expenses(), [])

    def test_update_expense(self):
        expense_id = self.tracker.add_expense(1000, "Food", "Lunch", TODAY.isoformat())
        self.tracker.update_expense(expense_id, 1500, "Transport", "Boda", TODAY.isoformat())
        expense = self.tracker.get_expense(expense_id)
        self.assertEqual((expense["amount"], expense["category"]), (1500, "Transport"))

    def test_update_with_invalid_data_changes_nothing(self):
        expense_id = self.tracker.add_expense(1000, "Food", "Lunch", TODAY.isoformat())
        with self.assertRaises(ExpenseError):
            self.tracker.update_expense(expense_id, "abc", "Food", "Lunch", TODAY.isoformat())
        self.assertEqual(self.tracker.get_expense(expense_id)["amount"], 1000)

    def test_delete_expense(self):
        expense_id = self.tracker.add_expense(1000, "Food", "", TODAY.isoformat())
        self.tracker.delete_expense(expense_id)
        self.assertIsNone(self.tracker.get_expense(expense_id))
        with self.assertRaises(ExpenseError):
            self.tracker.delete_expense(expense_id)

    def test_filter_by_month_and_category(self):
        self.tracker.add_expense(1000, "Food", "", day_in(THIS_MONTH, 1))
        self.tracker.add_expense(2000, "Rent", "", day_in(THIS_MONTH, 1))
        self.tracker.add_expense(3000, "Food", "", day_in(LAST_MONTH, 15))
        self.assertEqual(len(self.tracker.expenses(month=THIS_MONTH)), 2)
        self.assertEqual(len(self.tracker.expenses(category="Food")), 2)
        self.assertEqual(len(self.tracker.expenses(month=THIS_MONTH, category="Food")), 1)

    def test_expenses_are_newest_first(self):
        self.tracker.add_expense(1000, "Food", "older", day_in(LAST_MONTH, 10))
        self.tracker.add_expense(2000, "Food", "newer", day_in(THIS_MONTH, 1))
        self.assertEqual(self.tracker.expenses()[0]["description"], "newer")

    def test_months_with_data(self):
        self.tracker.add_expense(1000, "Food", "", day_in(LAST_MONTH, 10))
        self.tracker.add_expense(1000, "Food", "", day_in(THIS_MONTH, 1))
        self.assertEqual(self.tracker.months(), [THIS_MONTH, LAST_MONTH])


class TestReports(TrackerTestCase):
    def test_monthly_report_totals_and_categories(self):
        self.tracker.add_expense(30000, "Food", "", day_in(THIS_MONTH, 1))
        self.tracker.add_expense(10000, "Food", "", day_in(THIS_MONTH, 1))
        self.tracker.add_expense(60000, "Rent", "", day_in(THIS_MONTH, 1))
        report = self.tracker.monthly_report(THIS_MONTH)

        self.assertEqual(report["total"], 100000)
        self.assertEqual(report["count"], 3)
        self.assertEqual(report["largest"]["amount"], 60000)
        self.assertEqual(
            [(c["name"], c["amount"], c["percent"]) for c in report["categories"]],
            [("Rent", 60000, 60.0), ("Food", 40000, 40.0)],
        )

    def test_daily_average_uses_days_so_far_this_month(self):
        self.tracker.add_expense(TODAY.day * 1000, "Food", "", TODAY.isoformat())
        report = self.tracker.monthly_report(THIS_MONTH)
        self.assertAlmostEqual(report["daily_average"], 1000)

    def test_daily_average_uses_whole_month_for_past_months(self):
        self.tracker.add_expense(31000, "Food", "", "2025-01-15")
        self.assertAlmostEqual(self.tracker.monthly_report("2025-01")["daily_average"], 1000)

    def test_change_compared_with_previous_month(self):
        self.tracker.add_expense(100000, "Food", "", day_in(LAST_MONTH, 10))
        self.tracker.add_expense(120000, "Food", "", day_in(THIS_MONTH, 1))
        report = self.tracker.monthly_report(THIS_MONTH)
        self.assertAlmostEqual(report["change_percent"], 20.0)
        self.assertEqual(report["previous_total"], 100000)

    def test_empty_month_report(self):
        report = self.tracker.monthly_report("2025-01")
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["categories"], [])
        self.assertIsNone(report["largest"])
        self.assertIsNone(report["change_percent"])


class TestStorage(unittest.TestCase):
    def test_data_is_saved_between_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "expenses.db")
            first = ExpenseTracker(path)
            first.add_expense(5000, "Food", "Saved", TODAY.isoformat())
            first.close()

            second = ExpenseTracker(path)
            self.assertEqual(second.expenses()[0]["description"], "Saved")
            self.assertEqual(len(second.categories()), len(DEFAULT_CATEGORIES))
            second.close()

    def test_export_csv(self):
        tracker = ExpenseTracker(":memory:")
        tracker.add_expense(1000, "Food", "First", day_in(LAST_MONTH, 10))
        tracker.add_expense(2000, "Rent", "Second", day_in(THIS_MONTH, 1))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "export.csv")
            self.assertEqual(tracker.export_csv(path), 2)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["Date", "Category", "Description", "Amount (UGX)"])
            self.assertEqual(rows[1][2], "First")  # oldest first

            self.assertEqual(tracker.export_csv(path, month=THIS_MONTH), 1)
        tracker.close()

    def test_sample_data_loads(self):
        tracker = ExpenseTracker(":memory:")
        load_sample_data(tracker)
        self.assertEqual(len(tracker.months()), 3)
        self.assertGreater(tracker.monthly_report(THIS_MONTH)["total"], 0)
        tracker.close()


if __name__ == "__main__":
    unittest.main()
