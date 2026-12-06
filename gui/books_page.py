"""Books page: add, search, sort and delete books."""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from gui.base_page import BasePage
from gui.widgets import Card, Column, DataTable, labeled


class BooksPage(BasePage):
    title = "Books"
    subtitle = "Add titles, search the catalogue and manage what you own."

    def __init__(self, parent, ctx):
        super().__init__(parent, ctx)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.v_serial, self.v_title, self.v_author = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_type = tk.StringVar(value=config.BOOK_TYPES[0])
        self.v_copies = tk.StringVar(value="1")
        self.v_cond = tk.StringVar(value=config.DEFAULT_CONDITION)
        self.v_search = tk.StringVar()
        self.v_sort = tk.StringVar(value=config.DEFAULT_SORT)

        self._build_form()
        self._build_catalogue()

    # ------------------------------------------------------------------
    def _build_form(self):
        card = Card(self, "Add a new book")
        card.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        body = card.body
        for col in range(4):
            body.columnconfigure(col, weight=1, uniform="form")

        fields = (
            (0, 0, "Serial no.", lambda p: ttk.Entry(p, textvariable=self.v_serial)),
            (0, 1, "Title", lambda p: ttk.Entry(p, textvariable=self.v_title)),
            (0, 2, "Author", lambda p: ttk.Entry(p, textvariable=self.v_author)),
            (0, 3, "Type", lambda p: ttk.Combobox(p, textvariable=self.v_type, state="readonly",
                                                   values=list(config.BOOK_TYPES))),
            (1, 0, "No. of copies", lambda p: ttk.Spinbox(p, from_=1, to=config.MAX_COPIES_PER_ACTION,
                                                           textvariable=self.v_copies)),
            (1, 1, "Condition", lambda p: ttk.Combobox(p, textvariable=self.v_cond, state="readonly",
                                                        values=list(config.CONDITIONS))),
        )
        for row, col, label, factory in fields:
            frame, widget = labeled(body, label, factory)
            frame.grid(row=row, column=col, sticky="ew", padx=(0, 12), pady=(0, 10))
            if not isinstance(widget, ttk.Combobox):
                widget.bind("<Return>", lambda _e: self.on_add_book())
            if label == "Serial no.":
                self.serial_entry = widget

        ttk.Button(body, text="＋  Add book", style="Accent.TButton", cursor="hand2",
                   command=self.on_add_book).grid(row=1, column=3, sticky="se", padx=(0, 12), pady=(0, 10))

    def _build_catalogue(self):
        card = Card(self, "Catalogue")
        card.grid(row=1, column=0, sticky="nsew")
        self.count_label = ttk.Label(card.header, text="", style="Muted.TLabel")
        self.count_label.pack(side="right")

        toolbar = ttk.Frame(card.body, style="Inner.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(toolbar, text="Search", style="Card.TLabel").pack(side="left")
        search = ttk.Entry(toolbar, textvariable=self.v_search, width=34)
        search.pack(side="left", padx=(8, 6))
        ttk.Button(toolbar, text="Clear", cursor="hand2",
                   command=lambda: self.v_search.set("")).pack(side="left", padx=(0, 18))
        ttk.Label(toolbar, text="Sort by", style="Card.TLabel").pack(side="left", padx=(0, 8))
        sort_box = ttk.Combobox(toolbar, textvariable=self.v_sort, state="readonly", width=18,
                                values=list(config.SORT_OPTIONS.keys()))
        sort_box.pack(side="left")
        sort_box.bind("<<ComboboxSelected>>", lambda _e: self._on_sort_selected())
        self.v_search.trace_add("write", lambda *_: self.refresh())

        actions = ttk.Frame(card.body, style="Inner.TFrame")
        actions.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Label(actions, text="Amber rows have no copy available to lend.",
                  style="Hint.TLabel").pack(side="left")
        ttk.Button(actions, text="Delete selected book", style="Danger.TButton", cursor="hand2",
                   command=self.on_delete_book).pack(side="right")

        self.table = DataTable(
            card.body,
            (Column("Serial No", 92), Column("Title", 200, stretch=True), Column("Author", 160),
             Column("Type", 112), Column("Total Copies", 108, "center"),
             Column("Issued", 72, "center"), Column("Available", 88, "center")),
            height=9, empty_text="No books yet. Add your first title above.")
        self.table.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    def _on_sort_selected(self):
        self.table.clear_sort()   # the drop-down takes over from any heading sort
        self.refresh()

    def on_add_book(self):
        ok, book = self.run(
            lambda: self.services.books.add_book(
                self.v_serial.get(), self.v_title.get(), self.v_author.get(),
                self.v_type.get(), self.v_copies.get(), self.v_cond.get()),
            success=lambda b: f"Added '{b.title}' ({b.book_type}) with {self.v_copies.get().strip()} "
                              f"cop{'y' if self.v_copies.get().strip() == '1' else 'ies'}.",
            error_title="Cannot add book",
            refresh=False)
        if not ok:
            return
        for var in (self.v_serial, self.v_title, self.v_author):
            var.set("")
        self.v_type.set(config.BOOK_TYPES[0])
        self.v_copies.set("1")
        self.v_cond.set(config.DEFAULT_CONDITION)
        self.ctx.refresh_all()
        self.serial_entry.focus_set()

    def on_delete_book(self):
        row = self.table.selected_row()
        if row is None:
            self.warn("Select a book", "Click a book in the table first.")
            return
        serial_no, title = row[0], row[1]
        if not messagebox.askyesno(
                "Confirm delete",
                f"Delete '{title}' (Serial No. {serial_no}) and all its copy/issue history?",
                icon="warning", parent=self.winfo_toplevel()):
            return
        self.run(lambda: self.services.books.delete_book(serial_no),
                 success=f"Deleted '{title}'.", error_title="Cannot delete book")

    def refresh(self):
        books = self.load(
            lambda: self.services.books.search_books(self.v_search.get(), self.v_sort.get()), [])
        self.table.set_rows([b.as_row() for b in books],
                            ["warn" if b.total_copies and b.available_copies == 0 else "" for b in books])
        n = len(books)
        self.count_label.configure(text=f"{n} title{'s' if n != 1 else ''}")
