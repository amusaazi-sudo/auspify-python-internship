"""
Expense Tracker System
Auspify Technologies - Python Development Internship (Task 5)
Author: Aliyer Bakers Musaazi

A desktop app to record, categorise and analyse daily expenses.
Data is stored in SQLite (expenses.db) and can be exported to CSV.

Run with:        py expense_app.py
Demo with data:  py expense_app.py --demo
"""

import os
import sys
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, simpledialog, ttk

from expense_db import ExpenseError, ExpenseTracker, format_money, month_key, month_label

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "Segoe UI"
ALL_MONTHS = "All months"
ALL_CATEGORIES = "All categories"

COLORS = {
    "window": "#1e1f26",
    "panel": "#262833",
    "field": "#2f313d",
    "border": "#3d4051",
    "text": "#ffffff",
    "muted": "#8b8d98",
    "accent": "#ff9f0a",
    "accent_hover": "#ffb340",
    "success": "#30d158",
    "error": "#ff6b6b",
    "button": "#3d4051",
    "button_hover": "#4a4e63",
}

# Colours for the bars in the category chart
CHART_COLORS = ["#ff9f0a", "#30d158", "#0a84ff", "#bf5af2", "#ff375f",
                "#64d2ff", "#ffd60a", "#ac8e68", "#5e5ce6", "#8b8d98"]


class ExpenseApp:
    """The main window with three tabs: Expenses, Monthly Report and Categories."""

    def __init__(self, root, tracker):
        self.root = root
        self.tracker = tracker
        self.editing_id = None  # id of the expense being edited, if any

        root.title("Expense Tracker")
        root.configure(bg=COLORS["window"])
        root.geometry("1060x680")
        root.minsize(960, 620)

        self._setup_styles()
        self._build_header()

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.expenses_tab = ttk.Frame(notebook, padding=14)
        self.report_tab = ttk.Frame(notebook, padding=14)
        self.categories_tab = ttk.Frame(notebook, padding=14)
        notebook.add(self.expenses_tab, text="  Expenses  ")
        notebook.add(self.report_tab, text="  Monthly Report  ")
        notebook.add(self.categories_tab, text="  Categories  ")

        self._build_expenses_tab()
        self._build_report_tab()
        self._build_categories_tab()
        self.refresh_all()

    # ================= Styling =================

    def _setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        c = COLORS

        style.configure(".", background=c["window"], foreground=c["text"], font=(FONT, 10),
                        bordercolor=c["border"], lightcolor=c["border"], darkcolor=c["border"],
                        troughcolor=c["panel"], focuscolor=c["accent"])
        style.configure("TFrame", background=c["window"])
        style.configure("Panel.TFrame", background=c["panel"])
        style.configure("TLabel", background=c["window"], foreground=c["text"])
        style.configure("Panel.TLabel", background=c["panel"])
        style.configure("Muted.TLabel", background=c["window"], foreground=c["muted"])
        style.configure("PanelMuted.TLabel", background=c["panel"], foreground=c["muted"])
        style.configure("Title.TLabel", font=(FONT, 20, "bold"))
        style.configure("Heading.TLabel", background=c["panel"], font=(FONT, 12, "bold"))
        style.configure("CardValue.TLabel", background=c["panel"], font=(FONT, 17, "bold"))
        style.configure("Success.TLabel", background=c["panel"], foreground=c["success"])
        style.configure("Error.TLabel", background=c["panel"], foreground=c["error"])

        style.configure("TButton", background=c["button"], foreground=c["text"],
                        borderwidth=0, padding=(12, 7), font=(FONT, 10))
        style.map("TButton", background=[("disabled", c["panel"]), ("active", c["button_hover"])],
                  foreground=[("disabled", c["muted"])])
        style.configure("Accent.TButton", background=c["accent"], foreground="#1e1f26",
                        font=(FONT, 10, "bold"))
        style.map("Accent.TButton", background=[("active", c["accent_hover"])])

        style.configure("TEntry", fieldbackground=c["field"], foreground=c["text"],
                        insertcolor=c["text"], padding=6)
        style.configure("TCombobox", fieldbackground=c["field"], background=c["button"],
                        foreground=c["text"], arrowcolor=c["text"], padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", c["field"])],
                  foreground=[("readonly", c["text"])],
                  selectbackground=[("readonly", c["field"])],
                  selectforeground=[("readonly", c["text"])])
        self.root.option_add("*TCombobox*Listbox.background", c["field"])
        self.root.option_add("*TCombobox*Listbox.foreground", c["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#1e1f26")

        style.configure("Treeview", background=c["panel"], fieldbackground=c["panel"],
                        foreground=c["text"], rowheight=28, borderwidth=0)
        style.map("Treeview", background=[("selected", c["border"])])
        style.configure("Treeview.Heading", background=c["field"], foreground=c["muted"],
                        font=(FONT, 10, "bold"), borderwidth=0, padding=6)
        style.map("Treeview.Heading", background=[("active", c["border"])])

        style.configure("TNotebook", background=c["window"], borderwidth=0,
                        bordercolor=c["window"], lightcolor=c["window"], darkcolor=c["window"])
        style.configure("TNotebook.Tab", background=c["panel"], foreground=c["muted"],
                        padding=(14, 8), font=(FONT, 10, "bold"), borderwidth=0,
                        bordercolor=c["window"], lightcolor=c["panel"], darkcolor=c["panel"])
        style.map("TNotebook.Tab", background=[("selected", c["field"])],
                  foreground=[("selected", c["accent"])])

    # ================= Header =================

    def _build_header(self):
        header = ttk.Frame(self.root, padding=(16, 14, 16, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Expense Tracker", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="  Record, categorise and analyse your spending",
                  style="Muted.TLabel").pack(side="left", pady=(8, 0))
        self.header_total = ttk.Label(header, text="", font=(FONT, 11, "bold"),
                                      foreground=COLORS["accent"])
        self.header_total.pack(side="right")

    # ================= Expenses tab =================

    def _build_expenses_tab(self):
        tab = self.expenses_tab
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        # ----- Form -----
        form = ttk.Frame(tab, style="Panel.TFrame", padding=16)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 14))

        self.form_title = ttk.Label(form, text="Add expense", style="Heading.TLabel")
        self.form_title.pack(anchor="w", pady=(0, 10))

        self.amount_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.description_var = tk.StringVar()

        self._form_field(form, "Amount (UGX)", ttk.Entry(form, textvariable=self.amount_var, width=28))
        self.category_box = ttk.Combobox(form, textvariable=self.category_var, state="readonly", width=26)
        self._form_field(form, "Category", self.category_box)

        date_row = ttk.Frame(form, style="Panel.TFrame")
        ttk.Entry(date_row, textvariable=self.date_var, width=17).pack(side="left")
        ttk.Button(date_row, text="Today", command=lambda: self.date_var.set(date.today().isoformat())
                   ).pack(side="left", padx=(6, 0))
        self._form_field(form, "Date (YYYY-MM-DD)", date_row)

        self._form_field(form, "Description (optional)",
                         ttk.Entry(form, textvariable=self.description_var, width=28))

        self.save_button = ttk.Button(form, text="Add expense", style="Accent.TButton",
                                      command=self.save_expense)
        self.save_button.pack(fill="x", pady=(8, 0))
        self.cancel_button = ttk.Button(form, text="Cancel edit", command=self.reset_form)

        self.form_message = ttk.Label(form, text="", style="Success.TLabel", wraplength=230)
        self.form_message.pack(anchor="w", pady=(12, 0))

        # ----- List -----
        right = ttk.Frame(tab)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        filters = ttk.Frame(right)
        filters.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(filters, text="Show:", style="Muted.TLabel").pack(side="left")
        self.filter_month = ttk.Combobox(filters, state="readonly", width=16)
        self.filter_month.pack(side="left", padx=(8, 6))
        self.filter_category = ttk.Combobox(filters, state="readonly", width=18)
        self.filter_category.pack(side="left")
        for box in (self.filter_month, self.filter_category):
            box.bind("<<ComboboxSelected>>", lambda e: self.refresh_expense_list())
        ttk.Button(filters, text="Export CSV", command=self.export_list).pack(side="right")

        table_frame = ttk.Frame(right)
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("date", "category", "description", "amount")
        self.expense_table = ttk.Treeview(table_frame, columns=columns, show="headings",
                                          selectmode="browse")
        for column, heading, width, anchor in [
            ("date", "Date", 100, "w"),
            ("category", "Category", 130, "w"),
            ("description", "Description", 260, "w"),
            ("amount", "Amount", 130, "e"),
        ]:
            self.expense_table.heading(column, text=heading, anchor=anchor)
            self.expense_table.column(column, width=width, anchor=anchor,
                                      stretch=column == "description")
        self.expense_table.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.expense_table.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.expense_table.configure(yscrollcommand=scrollbar.set)
        self.expense_table.bind("<Double-1>", lambda e: self.edit_selected())
        self.expense_table.bind("<Delete>", lambda e: self.delete_selected())
        self.expense_table.tag_configure("odd", background=COLORS["field"])

        bottom = ttk.Frame(right)
        bottom.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.list_summary = ttk.Label(bottom, text="", font=(FONT, 10, "bold"))
        self.list_summary.pack(side="left")
        ttk.Button(bottom, text="Delete", command=self.delete_selected).pack(side="right")
        ttk.Button(bottom, text="Edit", command=self.edit_selected).pack(side="right", padx=6)

    def _form_field(self, parent, label, widget):
        ttk.Label(parent, text=label, style="PanelMuted.TLabel").pack(anchor="w", pady=(6, 3))
        widget.pack(anchor="w", fill="x")

    def _show_form_message(self, text, error=False):
        self.form_message.configure(text=text, style="Error.TLabel" if error else "Success.TLabel")

    def save_expense(self):
        values = (self.amount_var.get(), self.category_var.get(),
                  self.description_var.get(), self.date_var.get())
        try:
            if self.editing_id is None:
                new_id = self.tracker.add_expense(values[0], values[1], values[2], values[3])
                saved = self.tracker.get_expense(new_id)
                message = f"Added {format_money(saved['amount'])} to {saved['category']}."
            else:
                self.tracker.update_expense(self.editing_id, *values)
                message = "Expense updated."
        except ExpenseError as error:
            self._show_form_message(str(error), error=True)
            return
        self.reset_form()
        self._show_form_message(message)
        self.refresh_all()

    def reset_form(self):
        self.editing_id = None
        self.amount_var.set("")
        self.description_var.set("")
        self.date_var.set(date.today().isoformat())
        self.form_title.configure(text="Add expense")
        self.save_button.configure(text="Add expense")
        self.cancel_button.pack_forget()
        self._show_form_message("")

    def _selected_expense_id(self):
        selection = self.expense_table.selection()
        if not selection:
            messagebox.showinfo("No expense selected", "Select an expense in the list first.")
            return None
        return int(selection[0])

    def edit_selected(self):
        expense_id = self._selected_expense_id()
        if expense_id is None:
            return
        expense = self.tracker.get_expense(expense_id)
        if expense is None:
            self.refresh_all()
            return
        self.editing_id = expense_id
        amount = expense["amount"]
        self.amount_var.set(f"{amount:.0f}" if float(amount).is_integer() else f"{amount:.2f}")
        self.category_var.set(expense["category"])
        self.date_var.set(expense["spent_on"])
        self.description_var.set(expense["description"])
        self.form_title.configure(text="Edit expense")
        self.save_button.configure(text="Save changes")
        self.cancel_button.pack(fill="x", pady=(6, 0), after=self.save_button)
        self._show_form_message("Change the details, then click Save changes.")

    def delete_selected(self):
        expense_id = self._selected_expense_id()
        if expense_id is None:
            return
        expense = self.tracker.get_expense(expense_id)
        if expense is None:
            self.refresh_all()
            return
        details = f"{format_money(expense['amount'])} · {expense['category']} · {expense['spent_on']}"
        if not messagebox.askyesno("Delete expense", f"Delete this expense?\n\n{details}"):
            return
        self.tracker.delete_expense(expense_id)
        if self.editing_id == expense_id:
            self.reset_form()
        self._show_form_message("Expense deleted.")
        self.refresh_all()

    def export_list(self):
        month = self._selected_filter_month()
        name = f"expenses_{month or 'all'}.csv"
        path = filedialog.asksaveasfilename(
            title="Export expenses to CSV", initialfile=name, defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")])
        if path:
            count = self.tracker.export_csv(path, month=month)
            messagebox.showinfo("Export complete", f"Saved {count} expenses to:\n{path}")

    def _selected_filter_month(self):
        label = self.filter_month.get()
        return self.month_lookup.get(label) if label != ALL_MONTHS else None

    # ================= Report tab =================

    def _build_report_tab(self):
        tab = self.report_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        top = ttk.Frame(tab)
        top.grid(row=0, column=0, sticky="ew")
        ttk.Label(top, text="Month:", style="Muted.TLabel").pack(side="left")
        self.report_month = ttk.Combobox(top, state="readonly", width=18)
        self.report_month.pack(side="left", padx=8)
        self.report_month.bind("<<ComboboxSelected>>", lambda e: self.refresh_report())
        ttk.Button(top, text="Export month to CSV", command=self.export_report_month).pack(side="right")

        cards = ttk.Frame(tab)
        cards.grid(row=1, column=0, sticky="ew", pady=14)
        self.cards = {}
        for index, (key, title) in enumerate([
            ("total", "Total spent"),
            ("count", "Expenses"),
            ("average", "Daily average"),
            ("change", "Vs previous month"),
        ]):
            cards.columnconfigure(index, weight=1, uniform="cards")
            card = ttk.Frame(cards, style="Panel.TFrame", padding=(14, 10))
            card.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 10, 0))
            ttk.Label(card, text=title, style="PanelMuted.TLabel").pack(anchor="w")
            value = ttk.Label(card, text="", style="CardValue.TLabel")
            value.pack(anchor="w")
            note = ttk.Label(card, text="", style="PanelMuted.TLabel")
            note.pack(anchor="w")
            self.cards[key] = (value, note)

        body = ttk.Frame(tab, style="Panel.TFrame", padding=14)
        body.grid(row=2, column=0, sticky="nsew")
        ttk.Label(body, text="Spending by category", style="Heading.TLabel").pack(anchor="w")
        self.chart = tk.Canvas(body, bg=COLORS["panel"], highlightthickness=0)
        self.chart.pack(fill="both", expand=True, pady=(8, 0))
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        self.current_report = None

    def _selected_report_month(self):
        return self.month_lookup.get(self.report_month.get())

    def refresh_report(self):
        month = self._selected_report_month() or month_key(date.today().year, date.today().month)
        report = self.tracker.monthly_report(month)
        self.current_report = report

        self.cards["total"][0].configure(text=format_money(report["total"]))
        self.cards["total"][1].configure(text=report["label"])
        self.cards["count"][0].configure(text=str(report["count"]))
        largest = report["largest"]
        self.cards["count"][1].configure(
            text=f"Largest: {format_money(largest['amount'])} ({largest['category']})" if largest else "No expenses yet")
        self.cards["average"][0].configure(text=format_money(round(report["daily_average"])))
        self.cards["average"][1].configure(text="per day")

        change = report["change_percent"]
        value_label, note_label = self.cards["change"]
        if change is None:
            value_label.configure(text="—", foreground=COLORS["text"])
            note_label.configure(text=f"No data for {report['previous_label']}")
        else:
            arrow = "▲" if change > 0 else "▼" if change < 0 else "■"
            color = COLORS["error"] if change > 0 else COLORS["success"]
            value_label.configure(text=f"{arrow} {abs(change):.1f}%", foreground=color)
            note_label.configure(text=f"{format_money(report['previous_total'])} in {report['previous_label']}")
        self.draw_chart()

    def draw_chart(self):
        """Draw a horizontal bar for each category."""
        canvas = self.chart
        canvas.delete("all")
        report = self.current_report
        width = canvas.winfo_width()
        if not report or width < 50:
            return
        if not report["categories"]:
            canvas.create_text(width / 2, 60, text="No expenses recorded for this month yet.",
                               fill=COLORS["muted"], font=(FONT, 11))
            return

        label_width, value_width, bar_height, gap = 140, 190, 22, 12
        bar_space = max(width - label_width - value_width, 40)
        largest = report["categories"][0]["amount"]
        for index, category in enumerate(report["categories"]):
            y = 8 + index * (bar_height + gap)
            color = CHART_COLORS[index % len(CHART_COLORS)]
            bar_length = max(bar_space * category["amount"] / largest, 3)
            canvas.create_text(0, y + bar_height / 2, text=category["name"], anchor="w",
                               fill=COLORS["text"], font=(FONT, 10))
            canvas.create_rectangle(label_width, y, label_width + bar_length, y + bar_height,
                                    fill=color, width=0)
            canvas.create_text(label_width + bar_length + 10, y + bar_height / 2, anchor="w",
                               text=f"{format_money(category['amount'])}  ({category['percent']:.1f}%)",
                               fill=COLORS["muted"], font=(FONT, 10))

    def export_report_month(self):
        month = self._selected_report_month()
        if not month:
            messagebox.showinfo("Nothing to export", "There are no expenses to export yet.")
            return
        path = filedialog.asksaveasfilename(
            title="Export month to CSV", initialfile=f"expenses_{month}.csv",
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if path:
            count = self.tracker.export_csv(path, month=month)
            messagebox.showinfo("Export complete", f"Saved {count} expenses to:\n{path}")

    # ================= Categories tab =================

    def _build_categories_tab(self):
        tab = self.categories_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        self.category_table = ttk.Treeview(tab, columns=("name", "uses"), show="headings",
                                           selectmode="browse")
        self.category_table.heading("name", text="Category", anchor="w")
        self.category_table.heading("uses", text="Expenses", anchor="e")
        self.category_table.column("name", width=260, anchor="w")
        self.category_table.column("uses", width=100, anchor="e", stretch=False)
        self.category_table.grid(row=0, column=0, sticky="nsew")
        self.category_table.tag_configure("odd", background=COLORS["field"])

        side = ttk.Frame(tab, style="Panel.TFrame", padding=16)
        side.grid(row=0, column=1, sticky="ns", padx=(14, 0))
        ttk.Label(side, text="Manage categories", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(side, text="New category", style="PanelMuted.TLabel").pack(anchor="w", pady=(12, 3))
        self.new_category_var = tk.StringVar()
        entry = ttk.Entry(side, textvariable=self.new_category_var, width=26)
        entry.pack(fill="x")
        entry.bind("<Return>", lambda e: self.add_category())
        ttk.Button(side, text="Add category", style="Accent.TButton",
                   command=self.add_category).pack(fill="x", pady=(8, 16))
        ttk.Button(side, text="Rename selected", command=self.rename_category).pack(fill="x")
        ttk.Button(side, text="Delete selected", command=self.delete_category).pack(fill="x", pady=(6, 0))
        ttk.Label(side, text="Deleting a category moves its\nexpenses to 'Other', so no\nspending is lost.",
                  style="PanelMuted.TLabel", justify="left").pack(anchor="w", pady=(14, 0))
        self.category_message = ttk.Label(side, text="", style="Success.TLabel", wraplength=210)
        self.category_message.pack(anchor="w", pady=(12, 0))

    def _show_category_message(self, text, error=False):
        self.category_message.configure(text=text, style="Error.TLabel" if error else "Success.TLabel")

    def _selected_category(self):
        selection = self.category_table.selection()
        if not selection:
            self._show_category_message("Select a category first.", error=True)
            return None
        return self.category_table.item(selection[0], "values")[0]

    def add_category(self):
        try:
            name = self.tracker.add_category(self.new_category_var.get())
        except ExpenseError as error:
            self._show_category_message(str(error), error=True)
            return
        self.new_category_var.set("")
        self._show_category_message(f"Added '{name}'.")
        self.refresh_all()

    def rename_category(self):
        name = self._selected_category()
        if not name:
            return
        new_name = simpledialog.askstring("Rename category", f"New name for '{name}':",
                                          initialvalue=name, parent=self.root)
        if new_name is None:
            return
        try:
            new_name = self.tracker.rename_category(name, new_name)
        except ExpenseError as error:
            self._show_category_message(str(error), error=True)
            return
        if self.category_var.get() == name:
            self.category_var.set(new_name)
        self._show_category_message(f"Renamed '{name}' to '{new_name}'.")
        self.refresh_all()

    def delete_category(self):
        name = self._selected_category()
        if not name:
            return
        uses = self.tracker.category_usage().get(name, 0)
        extra = f"\n\nIts {uses} expense(s) will be moved to 'Other'." if uses else ""
        if not messagebox.askyesno("Delete category", f"Delete the category '{name}'?{extra}"):
            return
        try:
            self.tracker.delete_category(name)
        except ExpenseError as error:
            self._show_category_message(str(error), error=True)
            return
        self._show_category_message(f"Deleted '{name}'.")
        self.refresh_all()

    # ================= Refreshing =================

    def refresh_all(self):
        """Reload every list, menu and report from the database."""
        categories = self.tracker.categories()
        months = self.tracker.months()
        this_month = month_key(date.today().year, date.today().month)
        if this_month not in months:
            months.insert(0, this_month)
        self.month_lookup = {month_label(m): m for m in months}
        month_labels = list(self.month_lookup)

        self.category_box["values"] = categories
        if self.category_var.get() not in categories:
            self.category_var.set(categories[0] if categories else "")

        self.filter_month["values"] = [ALL_MONTHS] + month_labels
        if self.filter_month.get() not in self.filter_month["values"]:
            self.filter_month.set(ALL_MONTHS)
        self.filter_category["values"] = [ALL_CATEGORIES] + categories
        if self.filter_category.get() not in self.filter_category["values"]:
            self.filter_category.set(ALL_CATEGORIES)

        self.report_month["values"] = month_labels
        if self.report_month.get() not in month_labels:
            self.report_month.set(month_label(this_month))

        self.refresh_expense_list()
        self.refresh_report()
        self.refresh_categories()

        this_month_total = self.tracker.monthly_report(this_month)["total"]
        self.header_total.configure(text=f"This month: {format_money(this_month_total)}")

    def refresh_expense_list(self):
        category = self.filter_category.get()
        expenses = self.tracker.expenses(
            month=self._selected_filter_month(),
            category=None if category in ("", ALL_CATEGORIES) else category,
        )
        table = self.expense_table
        table.delete(*table.get_children())
        for index, expense in enumerate(expenses):
            table.insert("", "end", iid=str(expense["id"]), tags=("odd",) if index % 2 else (),
                         values=(expense["spent_on"], expense["category"],
                                 expense["description"], format_money(expense["amount"])))
        total = sum(e["amount"] for e in expenses)
        noun = "expense" if len(expenses) == 1 else "expenses"
        self.list_summary.configure(text=f"{len(expenses)} {noun}  ·  Total {format_money(total)}")

    def refresh_categories(self):
        usage = self.tracker.category_usage()
        table = self.category_table
        table.delete(*table.get_children())
        for index, name in enumerate(self.tracker.categories()):
            table.insert("", "end", tags=("odd",) if index % 2 else (),
                         values=(name, usage.get(name, 0)))


def main():
    demo = "--demo" in sys.argv
    db_path = os.path.join(HERE, "demo_expenses.db" if demo else "expenses.db")
    if demo and os.path.exists(db_path):
        os.remove(db_path)  # start every demo with fresh sample data

    tracker = ExpenseTracker(db_path)
    if demo:
        from sample_data import load_sample_data
        load_sample_data(tracker)

    root = tk.Tk()
    ExpenseApp(root, tracker)
    try:
        root.mainloop()
    finally:
        tracker.close()


if __name__ == "__main__":
    main()
