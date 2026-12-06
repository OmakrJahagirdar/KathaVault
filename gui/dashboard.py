"""Dashboard: statistics cards plus lists of overdue and soon-due loans."""
from tkinter import ttk

import config
from gui.base_page import BasePage
from gui.widgets import Card, Column, DataTable, StatCard


class DashboardPage(BasePage):
    title = "Dashboard"
    subtitle = "A live overview of your collection and current loans."

    def __init__(self, parent, ctx):
        super().__init__(parent, ctx)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # ---- statistics cards ----
        cards = ttk.Frame(self)
        cards.grid(row=0, column=0, sticky="ew")
        specs = (
            ("Books", "Books", "titles listed"),
            ("Copies", "Copies", "copies owned"),
            ("Issued", "Issued", "on loan now"),
            ("Available", "Available", "ready to lend"),
            ("Overdue", "Overdue", "past due date"),
        )
        self.cards = {}
        for col, (kind, title, hint) in enumerate(specs):
            cards.columnconfigure(col, weight=1, uniform="stat")
            card = StatCard(cards, title, kind, hint)
            card.grid(row=0, column=col, sticky="nsew",
                      padx=(0 if col == 0 else 7, 0 if col == len(specs) - 1 else 7))
            self.cards[kind] = card

        # ---- loan lists ----
        lists = ttk.Frame(self)
        lists.grid(row=1, column=0, sticky="nsew", pady=(16, 0))
        lists.rowconfigure(0, weight=1)
        for col in (0, 1):
            lists.columnconfigure(col, weight=1, uniform="lists")

        overdue_card = Card(lists, "Overdue books")
        overdue_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.overdue_table = DataTable(
            overdue_card.body,
            (Column("Title", 120, stretch=True), Column("Borrower", 98),
             Column("Due date", 100), Column("Late by", 72)),
            height=8, empty_text="Nothing is overdue.")
        self.overdue_table.pack(fill="both", expand=True)

        soon_card = Card(lists, f"Due in the next {config.DUE_SOON_DAYS} days")
        soon_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.soon_table = DataTable(
            soon_card.body,
            (Column("Title", 120, stretch=True), Column("Borrower", 98),
             Column("Due date", 100), Column("Days left", 84)),
            height=8, empty_text="No loans are due soon.")
        self.soon_table.pack(fill="both", expand=True)

    def refresh(self):
        stats = self.load(self.services.stats.get_stats, None)
        if stats is not None:
            self.cards["Books"].set_value(stats.total_books)
            self.cards["Copies"].set_value(stats.total_copies)
            self.cards["Issued"].set_value(stats.issued_copies)
            self.cards["Available"].set_value(stats.available_copies)
            self.cards["Overdue"].set_value(stats.overdue_issues, alert=stats.overdue_issues > 0)

        today = self.services.issues.today
        overdue = self.load(self.services.issues.list_overdue, [])
        self.overdue_table.set_rows(
            [(i.title, i.borrower, i.due_date, f"{i.days_overdue(today)} d") for i in overdue],
            ["late"] * len(overdue))

        soon = self.load(self.services.issues.list_due_soon, [])
        self.soon_table.set_rows(
            [(i.title, i.borrower, i.due_date,
              "Today" if i.days_remaining(today) == 0 else f"{i.days_remaining(today)} d")
             for i in soon],
            ["warn" if i.days_remaining(today) <= 1 else "" for i in soon])
