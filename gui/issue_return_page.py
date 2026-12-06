"""Issue / Return page: lend a book, list active loans, take a book back."""
import tkinter as tk
from tkinter import ttk

import config
from gui.base_page import BasePage
from gui.widgets import Card, Column, DataTable, labeled
from services.exceptions import LibraryError


class IssueReturnPage(BasePage):
    title = "Issue / Return"
    subtitle = "Lend a book to a borrower and take it back when it returns."

    def __init__(self, parent, ctx):
        super().__init__(parent, ctx)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.v_serial, self.v_name = tk.StringVar(), tk.StringVar()
        self.v_days = tk.StringVar(value=str(config.DEFAULT_LOAN_DAYS))
        self.v_return_cond = tk.StringVar(value=config.DEFAULT_CONDITION)
        self.v_filter = tk.StringVar()

        self._build_issue_card()
        self._build_loans_card()

    # ------------------------------------------------------------------
    def _build_issue_card(self):
        card = Card(self, "Issue a book")
        card.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        body = card.body
        body.columnconfigure(0, weight=1, uniform="issue")
        body.columnconfigure(1, weight=2, uniform="issue")
        body.columnconfigure(2, weight=1, uniform="issue")

        fields = (
            ("Book serial no.", lambda p: ttk.Entry(p, textvariable=self.v_serial)),
            ("Issued to", lambda p: ttk.Entry(p, textvariable=self.v_name)),
            ("Days", lambda p: ttk.Spinbox(p, from_=config.MIN_LOAN_DAYS, to=config.MAX_LOAN_DAYS,
                                           textvariable=self.v_days)),
        )
        self.serial_entry = None
        for col, (label, factory) in enumerate(fields):
            frame, widget = labeled(body, label, factory)
            frame.grid(row=0, column=col, sticky="ew", padx=(0, 12))
            widget.bind("<Return>", lambda _e: self.on_issue())
            if self.serial_entry is None:
                self.serial_entry = widget

        ttk.Button(body, text="Issue book", style="Accent.TButton", cursor="hand2",
                   command=self.on_issue).grid(row=0, column=3, sticky="se")

        self.hint = ttk.Label(body, text="Enter a serial no. to see availability.", style="Hint.TLabel")
        self.hint.grid(row=1, column=0, columnspan=4, sticky="w", pady=(10, 0))
        for var in (self.v_serial, self.v_days):
            var.trace_add("write", lambda *_: self._update_hint())

    def _build_loans_card(self):
        card = Card(self, "Books currently issued")
        card.grid(row=1, column=0, sticky="nsew")

        ttk.Label(card.header, text="Filter", style="Card.TLabel").pack(side="left", padx=(18, 8))
        ttk.Entry(card.header, textvariable=self.v_filter, width=26).pack(side="left")
        self.count_label = ttk.Label(card.header, text="", style="Muted.TLabel")
        self.count_label.pack(side="right")
        self.v_filter.trace_add("write", lambda *_: self._apply_filter())

        bar = ttk.Frame(card.body, style="Inner.TFrame")
        bar.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Label(bar, text="Condition on return", style="Card.TLabel").pack(side="left", padx=(0, 8))
        ttk.Combobox(bar, textvariable=self.v_return_cond, values=list(config.CONDITIONS),
                     state="readonly", width=14).pack(side="left", padx=(0, 14))
        ttk.Button(bar, text="Return selected book", style="Accent.TButton", cursor="hand2",
                   command=self.on_return).pack(side="left")
        ttk.Label(bar, text="Overdue loans are highlighted in red.",
                  style="Hint.TLabel").pack(side="right")

        self.table = DataTable(
            card.body,
            (Column("Issue ID", 80), Column("Copy ID", 80), Column("Serial No", 84),
             Column("Title", 180, stretch=True), Column("Issued To", 115),
             Column("Issue Date", 92), Column("Days", 52, "center"),
             Column("Due Date", 92), Column("Status", 104)),
            height=8, empty_text="No books are out on loan.")
        self.table.pack(fill="both", expand=True)


    # ------------------------------------------------------------------
    def _update_hint(self):
        """Live availability + due-date preview under the issue form."""
        serial = self.v_serial.get().strip()
        if not serial:
            self.hint.configure(text="Enter a serial no. to see availability.", style="Hint.TLabel")
            return
        try:
            summary = self.services.books.get_availability(serial)
        except Exception:      # a hint must never raise
            self.hint.configure(text="", style="Hint.TLabel")
            return
        if summary is None:
            self.hint.configure(text="No book with that serial no.", style="HintBad.TLabel")
            return
        text = (f"{summary.title} - {summary.available_copies} of "
                f"{summary.total_copies} cop{'y' if summary.total_copies == 1 else 'ies'} available")
        style = "HintOk.TLabel" if summary.available_copies else "HintWarn.TLabel"
        try:
            text += f" - due {self.services.issues.compute_due_date(self.v_days.get()).isoformat()}"
        except LibraryError:
            pass
        self.hint.configure(text=text, style=style)

    def _apply_filter(self):
        self.table.set_filter(self.v_filter.get())
        self._update_count()

    def _update_count(self):
        shown, total = self.table.visible_count, self.table.total_count
        self.count_label.configure(
            text=f"{total} on loan" if shown == total else f"{shown} of {total} shown")

    def on_issue(self):
        ok, receipt = self.run(
            lambda: self.services.issues.issue_book(
                self.v_serial.get(), self.v_name.get(), self.v_days.get()),
            success=lambda r: f"Issued to {r.borrower}. Due date: {r.due_date}.",
            error_title="Cannot issue", refresh=False)
        if not ok:
            return
        self.v_serial.set("")
        self.v_name.set("")
        self.ctx.refresh_all()
        self.serial_entry.focus_set()

    def on_return(self):
        row = self.table.selected_row()
        if row is None:
            self.warn("Select a row", "Click a row in the table first.")
            return
        issue_id = row[0]
        self.run(lambda: self.services.issues.return_book(issue_id, self.v_return_cond.get()),
                 success="Book returned and condition updated.", error_title="Cannot return")

    def refresh(self):
        issues = self.load(self.services.issues.list_active_issues, [])
        today = self.services.issues.today
        rows, tags = [], []
        for i in issues:
            rows.append((i.issue_id, i.copy_id, i.serial_no, i.title, i.borrower,
                         i.issue_date, i.days, i.due_date, i.status_text(today)))
            late = i.days_overdue(today) > 0
            tags.append("late" if late else ("warn" if i.days_remaining(today) == 0 else ""))
        self.table.set_rows(rows, tags)
        self._update_count()
        self._update_hint()
