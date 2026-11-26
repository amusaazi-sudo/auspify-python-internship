"""
Expense Tracker - data layer.

All storage and calculations live here, separate from the GUI, so they can be
tested without opening a window. Data is stored in a SQLite database.
"""

import calendar
import csv
import sqlite3
from datetime import date, datetime, timedelta

CURRENCY = "UGX"
MAX_AMOUNT = 1_000_000_000
MAX_DESCRIPTION = 100
MAX_CATEGORY_NAME = 30
FALLBACK_CATEGORY = "Other"

DEFAULT_CATEGORIES = [
    "Food",
    "Transport",
    "Rent",
    "Utilities",
    "Airtime & Data",
    "Health",
    "Education",
    "Entertainment",
    "Shopping",
    FALLBACK_CATEGORY,
]


class ExpenseError(ValueError):
    """Raised when input is invalid, with a message that can be shown to the user."""


# ---------- Formatting and parsing helpers ----------


def format_money(amount):
    """1500 -> 'UGX 1,500', 1234.5 -> 'UGX 1,234.50'."""
    if float(amount).is_integer():
        return f"{CURRENCY} {amount:,.0f}"
    return f"{CURRENCY} {amount:,.2f}"


def parse_amount(text):
    """Turn user input such as '15,000' into a positive number."""
    cleaned = str(text).replace(",", "").replace(CURRENCY, "").strip()
    try:
        amount = float(cleaned)
    except ValueError:
        raise ExpenseError("Amount must be a number, e.g. 15000.") from None
    if amount != amount or amount in (float("inf"), float("-inf")):
        raise ExpenseError("Amount must be a number, e.g. 15000.")
    if amount <= 0:
        raise ExpenseError("Amount must be greater than zero.")
    if amount > MAX_AMOUNT:
        raise ExpenseError(f"Amount must be less than {format_money(MAX_AMOUNT)}.")
    return round(amount, 2)


def parse_date(text):
    """Check a date typed as YYYY-MM-DD and return it in that format."""
    text = str(text).strip()
    try:
        value = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ExpenseError("Date must be in the format YYYY-MM-DD, e.g. 2026-11-26.") from None
    if value > date.today():
        raise ExpenseError("Date cannot be in the future.")
    return value.isoformat()


def month_key(year, month):
    """(2026, 11) -> '2026-11'."""
    return f"{year:04d}-{month:02d}"


def month_label(key):
    """'2026-11' -> 'November 2026'."""
    year, month = map(int, key.split("-"))
    return f"{calendar.month_name[month]} {year}"


def previous_month(key):
    year, month = map(int, key.split("-"))
    first_day = date(year, month, 1)
    last_month = first_day - timedelta(days=1)
    return month_key(last_month.year, last_month.month)


# ---------- Database ----------


class ExpenseTracker:
    """Stores expenses and categories in SQLite and builds reports."""

    def __init__(self, db_path="expenses.db"):
        self.connection = sqlite3.connect(db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._create_tables()

    def close(self):
        self.connection.close()

    def _create_tables(self):
        with self.connection:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS categories (
                    id   INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE
                );
                CREATE TABLE IF NOT EXISTS expenses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount      REAL    NOT NULL CHECK (amount > 0),
                    category_id INTEGER NOT NULL REFERENCES categories(id),
                    description TEXT    NOT NULL DEFAULT '',
                    spent_on    TEXT    NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(spent_on);
                """
            )
            count = self.connection.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            if count == 0:
                self.connection.executemany(
                    "INSERT INTO categories (name) VALUES (?)",
                    [(name,) for name in DEFAULT_CATEGORIES],
                )

    # ----- Categories -----

    def categories(self):
        """Return all category names in alphabetical order, with 'Other' last."""
        rows = self.connection.execute("SELECT name FROM categories ORDER BY name").fetchall()
        names = [row["name"] for row in rows]
        if FALLBACK_CATEGORY in names:
            names.remove(FALLBACK_CATEGORY)
            names.append(FALLBACK_CATEGORY)
        return names

    def category_usage(self):
        """Return {category name: number of expenses}."""
        rows = self.connection.execute(
            """
            SELECT c.name, COUNT(e.id) AS uses
            FROM categories c LEFT JOIN expenses e ON e.category_id = c.id
            GROUP BY c.id
            """
        ).fetchall()
        return {row["name"]: row["uses"] for row in rows}

    def _clean_category_name(self, name):
        name = " ".join(str(name).split())
        if not name:
            raise ExpenseError("Category name cannot be empty.")
        if len(name) > MAX_CATEGORY_NAME:
            raise ExpenseError(f"Category name must be at most {MAX_CATEGORY_NAME} characters.")
        return name

    def _category_id(self, name):
        row = self.connection.execute(
            "SELECT id FROM categories WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            raise ExpenseError(f"Category '{name}' does not exist.")
        return row["id"]

    def add_category(self, name):
        name = self._clean_category_name(name)
        try:
            with self.connection:
                self.connection.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        except sqlite3.IntegrityError:
            raise ExpenseError(f"Category '{name}' already exists.") from None
        return name

    def rename_category(self, old_name, new_name):
        if old_name.strip().lower() == FALLBACK_CATEGORY.lower():
            raise ExpenseError(f"The '{FALLBACK_CATEGORY}' category cannot be renamed.")
        category_id = self._category_id(old_name)
        new_name = self._clean_category_name(new_name)
        try:
            with self.connection:
                self.connection.execute(
                    "UPDATE categories SET name = ? WHERE id = ?", (new_name, category_id)
                )
        except sqlite3.IntegrityError:
            raise ExpenseError(f"Category '{new_name}' already exists.") from None
        return new_name

    def delete_category(self, name):
        """Delete a category. Its expenses are moved to 'Other' so nothing is lost."""
        if name.strip().lower() == FALLBACK_CATEGORY.lower():
            raise ExpenseError(f"The '{FALLBACK_CATEGORY}' category cannot be deleted.")
        category_id = self._category_id(name)
        fallback_id = self._category_id(FALLBACK_CATEGORY)
        with self.connection:
            moved = self.connection.execute(
                "UPDATE expenses SET category_id = ? WHERE category_id = ?",
                (fallback_id, category_id),
            ).rowcount
            self.connection.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        return moved

    # ----- Expenses -----

    def _validate(self, amount, category, description, spent_on):
        amount = parse_amount(amount)
        category_id = self._category_id(category)
        description = " ".join(str(description).split())
        if len(description) > MAX_DESCRIPTION:
            raise ExpenseError(f"Description must be at most {MAX_DESCRIPTION} characters.")
        spent_on = parse_date(spent_on)
        return amount, category_id, description, spent_on

    def add_expense(self, amount, category, description="", spent_on=None):
        values = self._validate(
            amount, category, description, spent_on or date.today().isoformat()
        )
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO expenses (amount, category_id, description, spent_on) "
                "VALUES (?, ?, ?, ?)",
                values,
            )
        return cursor.lastrowid

    def update_expense(self, expense_id, amount, category, description, spent_on):
        values = self._validate(amount, category, description, spent_on)
        with self.connection:
            updated = self.connection.execute(
                "UPDATE expenses SET amount = ?, category_id = ?, description = ?, "
                "spent_on = ? WHERE id = ?",
                (*values, expense_id),
            ).rowcount
        if not updated:
            raise ExpenseError("That expense no longer exists.")

    def delete_expense(self, expense_id):
        with self.connection:
            deleted = self.connection.execute(
                "DELETE FROM expenses WHERE id = ?", (expense_id,)
            ).rowcount
        if not deleted:
            raise ExpenseError("That expense no longer exists.")

    def get_expense(self, expense_id):
        row = self.connection.execute(
            """
            SELECT e.id, e.amount, c.name AS category, e.description, e.spent_on
            FROM expenses e JOIN categories c ON c.id = e.category_id
            WHERE e.id = ?
            """,
            (expense_id,),
        ).fetchone()
        return dict(row) if row else None

    def expenses(self, month=None, category=None):
        """Return expenses, newest first. month is 'YYYY-MM'; None means all."""
        query = """
            SELECT e.id, e.amount, c.name AS category, e.description, e.spent_on
            FROM expenses e JOIN categories c ON c.id = e.category_id
            WHERE 1 = 1
        """
        params = []
        if month:
            query += " AND substr(e.spent_on, 1, 7) = ?"
            params.append(month)
        if category:
            query += " AND c.name = ?"
            params.append(category)
        query += " ORDER BY e.spent_on DESC, e.id DESC"
        return [dict(row) for row in self.connection.execute(query, params)]

    def months(self):
        """Months that have expenses, newest first, as 'YYYY-MM'."""
        rows = self.connection.execute(
            "SELECT DISTINCT substr(spent_on, 1, 7) AS month FROM expenses ORDER BY month DESC"
        ).fetchall()
        return [row["month"] for row in rows]

    # ----- Reports -----

    def monthly_report(self, month):
        """Build a spending summary for one month ('YYYY-MM')."""
        year, month_number = map(int, month.split("-"))
        expenses = self.expenses(month=month)
        total = sum(e["amount"] for e in expenses)

        by_category = {}
        for expense in expenses:
            by_category[expense["category"]] = by_category.get(expense["category"], 0) + expense["amount"]
        categories = sorted(by_category.items(), key=lambda item: item[1], reverse=True)

        # Average per day: whole month for past months, days so far for the current one
        today = date.today()
        if (year, month_number) == (today.year, today.month):
            days = today.day
        else:
            days = calendar.monthrange(year, month_number)[1]

        previous = previous_month(month)
        previous_total = sum(e["amount"] for e in self.expenses(month=previous))
        change = None
        if previous_total:
            change = (total - previous_total) / previous_total * 100

        return {
            "month": month,
            "label": month_label(month),
            "total": total,
            "count": len(expenses),
            "daily_average": total / days if days else 0,
            "largest": max(expenses, key=lambda e: e["amount"]) if expenses else None,
            "categories": [
                {
                    "name": name,
                    "amount": amount,
                    "percent": amount / total * 100 if total else 0,
                }
                for name, amount in categories
            ],
            "previous_label": month_label(previous),
            "previous_total": previous_total,
            "change_percent": change,
        }

    def export_csv(self, path, month=None):
        """Save expenses (all, or one month) to a CSV file. Returns the number of rows."""
        rows = self.expenses(month=month)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Category", "Description", f"Amount ({CURRENCY})"])
            for expense in reversed(rows):  # oldest first reads naturally in a spreadsheet
                writer.writerow(
                    [expense["spent_on"], expense["category"], expense["description"], expense["amount"]]
                )
        return len(rows)
