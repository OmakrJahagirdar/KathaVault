"""Reusable themed widgets: cards, stat cards, labelled fields and a data table."""
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, List, Optional, Sequence


# --------------------------------------------------------------------------
# Layout helpers
# --------------------------------------------------------------------------
class Card(ttk.Frame):
    """A bordered panel with an optional heading.

    Put content in ``card.body``; extra header widgets (counts, buttons) can
    be packed into ``card.header`` (``None`` when no title was given).
    """

    def __init__(self, parent, title=None, padding=18):
        super().__init__(parent, style="Card.TFrame", padding=padding)
        self.header = None
        if title:
            self.header = ttk.Frame(self, style="Inner.TFrame")
            self.header.pack(fill="x", pady=(0, 12))
            ttk.Label(self.header, text=title, style="CardHeading.TLabel").pack(side="left")
        self.body = ttk.Frame(self, style="Inner.TFrame")
        self.body.pack(fill="both", expand=True)


def labeled(parent, text, factory):
    """A small label-above-widget block.  Returns ``(frame, widget)``."""
    box = ttk.Frame(parent, style="Inner.TFrame")
    ttk.Label(box, text=text, style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 4))
    widget = factory(box)
    widget.pack(fill="x")
    return box, widget


class StatCard(ttk.Frame):
    """A dashboard figure with a coloured edge, a title and a caption."""

    def __init__(self, parent, title, kind, hint=""):
        super().__init__(parent, style="Card.TFrame")
        ttk.Frame(self, style=f"Stat{kind}.TFrame", width=5).pack(side="left", fill="y")
        body = ttk.Frame(self, style="Inner.TFrame", padding=(18, 14))
        body.pack(side="left", fill="both", expand=True)
        ttk.Label(body, text=title, style="CardTitle.TLabel").pack(anchor="w")
        self._value = ttk.Label(body, text="0", style="CardValue.TLabel")
        self._value.pack(anchor="w", pady=(4, 0))
        ttk.Label(body, text=hint, style="CardHint.TLabel").pack(anchor="w")
        self._alert_style = "CardValueAlert.TLabel"

    def set_value(self, value, alert=False):
        self._value.configure(text=f"{value:,}",
                              style=self._alert_style if alert else "CardValue.TLabel")


# --------------------------------------------------------------------------
# Data table
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Column:
    title: str
    width: int
    anchor: str = "w"
    stretch: bool = False


_KEEP_SELECTION = object()   # sentinel: "work out the selection from the current rows"


def _sort_key(value):
    """Numbers sort numerically, everything else case-insensitively."""
    if isinstance(value, (int, float)):
        return (0, float(value), "")
    text = "" if value is None else str(value)
    try:
        return (0, float(text), "")
    except ValueError:
        return (1, 0.0, text.lower())


class DataTable(ttk.Frame):
    """A Treeview with zebra striping, click-to-sort headings, a text filter,
    an empty-state message and selection that survives refreshes.

    Rows are kept as the original Python tuples, so :meth:`selected_row`
    returns real ints/strings rather than the strings Treeview stores.
    Row *tags* (``late``, ``warn``) highlight rows.
    """

    def __init__(self, parent, columns: Sequence[Column], *, height=10,
                 empty_text="Nothing to show yet."):
        super().__init__(parent, style="Inner.TFrame")
        self._columns = list(columns)
        self._titles = [c.title for c in self._columns]
        self._rows: List[tuple] = []
        self._tags: List[str] = []
        self._filter = ""
        self._sort_col: Optional[str] = None
        self._sort_desc = False

        self.tree = ttk.Treeview(self, columns=self._titles, show="headings",
                                 height=height, selectmode="browse")
        for col in self._columns:
            self.tree.heading(col.title, text=col.title, anchor=col.anchor,
                              command=lambda t=col.title: self._on_heading(t))
            # Stretch columns are sized by _fit_columns so nothing is ever clipped.
            self.tree.column(col.title, width=col.width, minwidth=60,
                             anchor=col.anchor, stretch=False)
        self._scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self._scroll_visible = False
        self.tree.configure(yscrollcommand=self._on_yscroll)
        self.tree.pack(side="left", fill="both", expand=True)

        self.tree.bind("<Configure>", self._fit_columns)
        self._empty_text = empty_text
        self._empty = ttk.Label(self, text=empty_text, style="Empty.TLabel")

    # ---- data ----
    def set_rows(self, rows, tags=None):
        # Remember the selection by its first-column value *before* the rows
        # change, because Treeview item ids are indexes into the old rows.
        selected_key = self._selected_key()
        self._rows = [tuple(r) for r in rows]
        self._tags = list(tags) if tags else [""] * len(self._rows)
        self._render(selected_key)

    def set_filter(self, text):
        self._filter = (text or "").strip().lower()
        self._render()

    def clear_sort(self):
        self._sort_col, self._sort_desc = None, False
        self._render()

    @property
    def visible_count(self):
        return len(self.tree.get_children())

    @property
    def total_count(self):
        return len(self._rows)

    # ---- selection ----
    def selected_row(self):
        selection = self.tree.selection()
        return self._rows[int(selection[0])] if selection else None

    def bind_select(self, callback: Callable[[], None]):
        self.tree.bind("<<TreeviewSelect>>", lambda _event: callback())

    # ---- theming ----
    def restyle(self, manager):
        t = manager.colors
        # Tag creation order sets priority: highlight tags must come after odd/even.
        self.tree.tag_configure("odd", background=t["row_alt"])
        self.tree.tag_configure("even", background=t["field"])
        self.tree.tag_configure("late", foreground=t["late"], background=t["late_bg"],
                                font=manager.fonts["bold"])
        self.tree.tag_configure("warn", foreground=t["warn"])

    # ---- internals ----
    def _on_yscroll(self, first, last):
        """Feed the scrollbar and show it only when the rows overflow."""
        self._scroll.set(first, last)
        needed = float(first) > 0.0 or float(last) < 1.0
        if needed and not self._scroll_visible:
            self._scroll.pack(side="right", fill="y")
        elif not needed and self._scroll_visible:
            self._scroll.pack_forget()
        else:
            return
        self._scroll_visible = needed

    def _fit_columns(self, _event=None):
        """Give the stretch column(s) whatever width the fixed columns leave over."""
        stretch = [c for c in self._columns if c.stretch]
        width = self.tree.winfo_width()
        if not stretch or width <= 1:
            return
        fixed = sum(c.width for c in self._columns if not c.stretch)
        share = max((width - fixed - 4) // len(stretch), 80)
        for col in stretch:
            self.tree.column(col.title, width=share)

    def _on_heading(self, title):
        if self._sort_col == title:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_col, self._sort_desc = title, False
        self._render()

    def _matches(self, row):
        if not self._filter:
            return True
        return any(self._filter in str(v).lower() for v in row)

    def _visible_indices(self):
        indices = [i for i, row in enumerate(self._rows) if self._matches(row)]
        if self._sort_col is not None:
            pos = self._titles.index(self._sort_col)
            indices.sort(key=lambda i: _sort_key(self._rows[i][pos]), reverse=self._sort_desc)
        return indices

    def _selected_key(self):
        row = self.selected_row()
        return str(row[0]) if row else None

    def _render(self, selected_key=_KEEP_SELECTION):
        if selected_key is _KEEP_SELECTION:
            selected_key = self._selected_key()

        self.tree.delete(*self.tree.get_children())
        restore = None
        for position, idx in enumerate(self._visible_indices()):
            row = self._rows[idx]
            highlight = self._tags[idx]
            if highlight == "late":
                tags = ["late"]            # carries its own background tint
            else:
                tags = ["odd" if position % 2 else "even"]
                if highlight:
                    tags.append(highlight)
            values = tuple("" if v is None else v for v in row)
            self.tree.insert("", "end", iid=str(idx), values=values, tags=tuple(tags))
            if selected_key is not None and str(row[0]) == selected_key:
                restore = str(idx)
        if restore is not None:
            self.tree.selection_set(restore)
            self.tree.see(restore)

        for col in self._columns:
            arrow = ""
            if col.title == self._sort_col:
                arrow = "  ▼" if self._sort_desc else "  ▲"
            self.tree.heading(col.title, text=col.title + arrow)

        if self.tree.get_children():
            self._empty.place_forget()
        else:
            filtered_out = bool(self._rows) and bool(self._filter)
            self._empty.configure(text="No matching records." if filtered_out else self._empty_text)
            self._empty.place(relx=0.5, rely=0.55, anchor="center")
