# Task 5 – Expense Tracker System

A desktop application for recording, categorising and analysing daily expenses, built with **Tkinter** and **SQLite**. Built as part of the **Auspify Technologies Python Development Internship**.

## Features
- **Expense recording**: add expenses with an amount, category, date and description. Edit or delete them later.
- **Category management**: 10 ready-made categories (Food, Transport, Rent, Utilities, Airtime & Data and more). Add, rename or delete your own. Deleting a category moves its expenses to "Other", so no spending is lost.
- **Data storage**: everything is saved in a local SQLite database (`expenses.db`) and kept between sessions.
- **Filtering**: view expenses by month and/or category, with a running count and total.
- **Monthly reports**: total spent, number of expenses, largest expense, daily average, change compared with the previous month, and a colour-coded bar chart of spending by category.
- **CSV export**: export all expenses, a filtered list or a single month to a CSV file that opens in Excel or Google Sheets.
- **Input validation**: clear messages for invalid amounts, impossible or future dates, missing categories, duplicate category names and over-long text.
- **Demo mode**: start with three months of sample data to explore the reports.
- **Modern dark theme**, matching the Task 3 calculator.

## Skills Practised
SQLite databases · SQL queries (JOIN, GROUP BY, filters) · CSV handling · Data processing · Tkinter GUI (ttk widgets, Treeview, Canvas) · Classes · Input validation · Unit testing

## How to Run
Requires Python 3.8+ with Tkinter. No extra libraries are needed: `sqlite3`, `csv` and `tkinter` are all part of Python's standard library.

```bash
cd task-5-expense-tracker
py expense_app.py
```

To explore the app with three months of sample data:
```bash
py expense_app.py --demo
```
Demo mode uses a separate database (`demo_expenses.db`) that is reset each time, so it never touches your real data.

## Screenshots
| Expenses | Monthly report |
|---|---|
| ![Expenses](screenshots/expenses.png) | ![Monthly report](screenshots/monthly-report.png) |

| Categories | Input validation |
|---|---|
| ![Categories](screenshots/categories.png) | ![Validation](screenshots/validation.png) |

## How It Works
The project is split into layers, so the data logic can be tested without opening a window:

| File | Responsibility |
|---|---|
| `expense_db.py` | The `ExpenseTracker` class: creates the database, validates input, stores and queries expenses and categories, builds monthly reports and exports CSV |
| `expense_app.py` | The Tkinter interface: three tabs (Expenses, Monthly Report, Categories) that call `ExpenseTracker` and redraw from its data |
| `sample_data.py` | Generates realistic sample expenses for demo mode |

### Database design
```
categories                     expenses
──────────                     ────────
id    INTEGER PK  ◄────┐       id           INTEGER PK
name  TEXT UNIQUE      └────── category_id  INTEGER FK
                               amount       REAL  (> 0)
                               description  TEXT
                               spent_on     TEXT  (YYYY-MM-DD)
```
- Category names are unique regardless of case, so "food" and "Food" can't both exist.
- Expenses reference their category by id, so renaming a category updates every expense instantly.
- Dates are stored as `YYYY-MM-DD` text, so months can be filtered with `substr(spent_on, 1, 7)` and sorted correctly.
- All SQL uses `?` placeholders rather than string formatting, which prevents SQL injection.

### Report calculations
- **Daily average** divides by the days elapsed so far for the current month, and by the full month length for past months.
- **Vs previous month** shows the percentage change: ▲ red means you spent more, ▼ green means you spent less.

## Testing
**31 unit tests** with Python's built-in `unittest` module cover input parsing, categories (add, rename, delete, protection of "Other"), adding, editing, deleting and filtering expenses, monthly reports, saving between sessions, CSV export and the sample data. Each test uses a temporary in-memory database, so your real data is never touched.

```bash
py -m unittest -v
```

## Project Structure
```
task-5-expense-tracker/
├── expense_app.py           # Tkinter interface (run this)
├── expense_db.py            # SQLite storage, validation, reports, CSV export
├── sample_data.py           # Sample data for demo mode
├── test_expense_tracker.py  # Unit tests
├── .gitignore               # Keeps *.db and *.csv files off GitHub
├── README.md
└── screenshots/
```

## Author
**Aliyer Bakers Musaazi** – [GitHub](https://github.com/amusaazi-sudo) · [LinkedIn](https://linkedin.com/in/aliyer-musaazi)
