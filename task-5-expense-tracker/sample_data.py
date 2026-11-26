"""
Sample expenses for demo mode (py expense_app.py --demo).

Creates three months of realistic data so the reports have something to show.
"""

import random
from datetime import date, timedelta

# (category, description, min amount, max amount, times per month)
SAMPLE_EXPENSES = [
    ("Rent", "Monthly rent", 450_000, 450_000, 1),
    ("Utilities", "Yaka electricity", 30_000, 60_000, 2),
    ("Utilities", "Water bill", 15_000, 25_000, 1),
    ("Airtime & Data", "Internet bundle", 20_000, 50_000, 3),
    ("Food", "Groceries at the market", 20_000, 70_000, 6),
    ("Food", "Lunch", 7_000, 15_000, 8),
    ("Transport", "Boda boda", 3_000, 10_000, 10),
    ("Transport", "Taxi to town", 2_000, 5_000, 6),
    ("Education", "Course materials", 25_000, 80_000, 1),
    ("Health", "Pharmacy", 10_000, 40_000, 1),
    ("Entertainment", "Football match", 10_000, 20_000, 1),
    ("Shopping", "Clothes", 30_000, 120_000, 1),
]


def load_sample_data(tracker, months=3, seed=7):
    """Add sample expenses for the current month and the months before it."""
    rng = random.Random(seed)
    today = date.today()
    first_of_month = today.replace(day=1)

    for offset in range(months):
        month_start = first_of_month
        for _ in range(offset):
            month_start = (month_start - timedelta(days=1)).replace(day=1)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        last_day = min(today, next_month - timedelta(days=1))
        days_available = (last_day - month_start).days

        for category, description, low, high, times in SAMPLE_EXPENSES:
            for _ in range(times):
                amount = round(rng.randint(low, high), -2)  # round to the nearest 100
                spent_on = month_start + timedelta(days=rng.randint(0, days_available))
                tracker.add_expense(amount, category, description, spent_on.isoformat())
