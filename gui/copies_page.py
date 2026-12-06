"""Copies page: view every physical copy, update its condition, add copies."""
import tkinter as tk
from tkinter import ttk

import config
from gui.base_page import BasePage
from gui.widgets import Card, Column, DataTable


class CopiesPage(BasePage):
    title = "Copies & Condition"
    subtitle = "Track every physical copy and keep its condition up to date."

    def __init__(self, parent, ctx):
        super().__init__(parent, ctx)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.v_filter = tk.StringVar()
        self.v_cond = tk.StringVar(value=config.DEFAULT_CONDITION)
        self.v_add_count = tk.StringVar(value="1")
        self.v_add_cond = tk.StringVar(value=config.DEFAULT_CONDITION)
        self.v_selected = tk.StringVar(value="Select a copy in the table to manage it.")

        self._build_table_card()
        self._build_action_cards()

    # ------------------------------------------------------------------
    def _build_table_card(self):
        card = Card(self, "All copies")
        card.grid(row=0, column=0, sticky="nsew")
        ttk.Label(card.header, text="Filter", style="Card.TLabel").pack(side="left", padx=(18, 8))
        ttk.Entry(card.header, textvariable=self.v_filter, width=26).pack(side="left")
        self.count_label = ttk.Label(card.header, text="", style="Muted.TLabel")
        self.count_label.pack(side="right")
        self.v_filter.trace_add("write", lambda *_: self._apply_filter())

        self.table = DataTable(
            card.body,
            (Column("Copy ID", 80), Column("Serial No", 110), Column("Title", 340, stretch=True),
             Column("Condition", 110), Column("Status", 110)),
            height=10, empty_text="No copies yet. Add a book to create copies.")
        self.table.pack(fill="both", expand=True)
        self.table.bind_select(self._on_select)

    def _build_action_cards(self):
        row = ttk.Frame(self)
        row.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        for col in (0, 1):
            row.columnconfigure(col, weight=1, uniform="actions")

        update = Card(row, "Update condition")
        update.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(update.body, textvariable=self.v_selected, style="Hint.TLabel",
                  wraplength=420).pack(anchor="w", pady=(0, 10))
        bar = ttk.Frame(update.body, style="Inner.TFrame")
        bar.pack(fill="x")
        ttk.Combobox(bar, textvariable=self.v_cond, values=list(config.CONDITIONS),
                     state="readonly", width=14).pack(side="left", padx=(0, 12))
        ttk.Button(bar, text="Update condition", style="Accent.TButton", cursor="hand2",
                   command=self.on_set_condition).pack(side="left")

        add = Card(row, "Add copies of the selected book")
        add.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(add.body, text="Adds new copies of the book shown in the selected row.",
                  style="Hint.TLabel").pack(anchor="w", pady=(0, 10))
        bar = ttk.Frame(add.body, style="Inner.TFrame")
        bar.pack(fill="x")
        ttk.Spinbox(bar, from_=1, to=config.MAX_COPIES_PER_ACTION, textvariable=self.v_add_count,
                    width=6).pack(side="left", padx=(0, 12))
        ttk.Combobox(bar, textvariable=self.v_add_cond, values=list(config.CONDITIONS),
                     state="readonly", width=14).pack(side="left", padx=(0, 12))
        ttk.Button(bar, text="Add copies", cursor="hand2",
                   command=self.on_add_copies).pack(side="left")

    # ------------------------------------------------------------------
    def _on_select(self):
        row = self.table.selected_row()
        if row is None:
            self.v_selected.set("Select a copy in the table to manage it.")
            return
        self.v_selected.set(f"Copy #{row[0]} - {row[2]} (currently {row[3]})")
        if row[3] in config.CONDITIONS:
            self.v_cond.set(row[3])

    def _apply_filter(self):
        self.table.set_filter(self.v_filter.get())
        self._update_count()

    def _update_count(self):
        shown, total = self.table.visible_count, self.table.total_count
        self.count_label.configure(
            text=f"{total} cop{'y' if total == 1 else 'ies'}" if shown == total
            else f"{shown} of {total} shown")

    def _require_selection(self):
        row = self.table.selected_row()
        if row is None:
            self.warn("Select a copy", "Click a copy in the table first.")
        return row

    def on_set_condition(self):
        row = self._require_selection()
        if row is None:
            return
        copy_id, condition = row[0], self.v_cond.get()
        self.run(lambda: self.services.copies.update_condition(copy_id, condition),
                 success=f"Copy #{copy_id} marked {condition}.", error_title="Cannot update condition")

    def on_add_copies(self):
        row = self._require_selection()
        if row is None:
            return
        serial_no, title = row[1], row[2]
        self.run(lambda: self.services.copies.add_copies(serial_no, self.v_add_count.get(),
                                                         self.v_add_cond.get()),
                 success=lambda n: f"Added {n} cop{'y' if n == 1 else 'ies'} of '{title}'.",
                 error_title="Cannot add copies")

    def refresh(self):
        copies = self.load(self.services.copies.list_copies, [])
        tags = []
        for c in copies:
            tags.append("late" if c.condition == "Lost" else ("warn" if c.condition == "Damaged" else ""))
        self.table.set_rows([c.as_row() for c in copies], tags)
        self._update_count()
