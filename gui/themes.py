"""Dark / light colour palettes and the ttk styling engine."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

import config

THEMES = {
    "dark": {
        "bg": "#11161b", "panel": "#1a2128", "field": "#232c35", "row_alt": "#1f2730",
        "fg": "#e8eef2", "muted": "#8c9aa6", "border": "#2b3641", "heading": "#212a33",
        "accent": "#3cb89a", "accent_hover": "#52c8ab", "accent_press": "#2d9b81",
        "accent_fg": "#06231c", "btn_hover": "#2a343e",
        "select_bg": "#1f5d4e", "select_fg": "#ffffff",
        "late": "#ff7b7b", "late_bg": "#3a2226", "warn": "#f0b44c", "ok": "#4fc98a",
        "sidebar": "#0b1210", "sidebar_fg": "#d4e4de", "sidebar_muted": "#6f8a80",
        "sidebar_hover": "#16231f", "sidebar_active": "#1d4036",
        "stat_books": "#8f7df0", "stat_copies": "#5aa2e8", "stat_issued": "#f0b44c",
        "stat_available": "#4fc98a", "stat_overdue": "#ff7b7b",
    },
    "light": {
        "bg": "#eff2f5", "panel": "#ffffff", "field": "#ffffff", "row_alt": "#f6f8fa",
        "fg": "#161d23", "muted": "#5b6874", "border": "#d9e0e6", "heading": "#eaeff3",
        "accent": "#0f8a72", "accent_hover": "#0c7560", "accent_press": "#0a6150",
        "accent_fg": "#ffffff", "btn_hover": "#e3e9ee",
        "select_bg": "#d3efe7", "select_fg": "#0b4a3d",
        "late": "#c62828", "late_bg": "#fdeaea", "warn": "#a86500", "ok": "#1b8a52",
        "sidebar": "#12332c", "sidebar_fg": "#dcebe6", "sidebar_muted": "#8fb0a5",
        "sidebar_hover": "#1b453c", "sidebar_active": "#23564a",
        "stat_books": "#6a58d6", "stat_copies": "#2f6fb5", "stat_issued": "#c47f0a",
        "stat_available": "#1b8a52", "stat_overdue": "#c62828",
    },
}

# Names used for stat-card accent edges (Style "Stat<Kind>.TFrame").
STAT_KINDS = ("Books", "Copies", "Issued", "Available", "Overdue")

_PREFERRED_FONTS = (
    "Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Ubuntu",
    "Cantarell", "Noto Sans", "DejaVu Sans", "Arial",
)


def pick_font_family(root):
    """First installed family from a cross-platform preference list."""
    installed = set(tkfont.families(root))
    for family in _PREFERRED_FONTS:
        if family in installed:
            return family
    return tkfont.nametofont("TkDefaultFont").actual("family")


class ThemeManager:
    """Applies a palette to every ttk style and to widgets that expose
    an ``restyle(manager)`` method (e.g. :class:`gui.widgets.DataTable`)."""

    def __init__(self, root, name=config.DEFAULT_THEME):
        self.root = root
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        family = pick_font_family(root)
        self.fonts = {
            "base": (family, 10),
            "bold": (family, 10, "bold"),
            "small": (family, 9),
            "nav": (family, 11),
            "nav_bold": (family, 11, "bold"),
            "brand": (family, 17, "bold"),
            "title": (family, 20, "bold"),
            "h2": (family, 12, "bold"),
            "stat": (family, 30, "bold"),
        }
        self.name = name if name in THEMES else config.DEFAULT_THEME

    @property
    def colors(self):
        return THEMES[self.name]

    # ------------------------------------------------------------------
    def apply(self, name):
        if name not in THEMES:
            name = config.DEFAULT_THEME
        self.name = name
        t, f, s = self.colors, self.fonts, self.style

        self.root.configure(bg=t["bg"])
        s.configure(
            ".", background=t["bg"], foreground=t["fg"], fieldbackground=t["field"],
            bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
            troughcolor=t["panel"], focuscolor=t["accent"], font=f["base"],
        )

        # ---- frames ----
        s.configure("TFrame", background=t["bg"])
        s.configure("Inner.TFrame", background=t["panel"])
        s.configure("Card.TFrame", background=t["panel"], relief="solid", borderwidth=1,
                    bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"])
        s.configure("Sidebar.TFrame", background=t["sidebar"])
        for kind in STAT_KINDS:
            colour = t[f"stat_{kind.lower()}"]
            s.configure(f"Stat{kind}.TFrame", background=colour)

        # ---- labels ----
        s.configure("TLabel", background=t["bg"], foreground=t["fg"], font=f["base"])
        s.configure("Title.TLabel", font=f["title"])
        s.configure("Subtitle.TLabel", foreground=t["muted"])
        s.configure("Date.TLabel", foreground=t["muted"], font=f["small"])
        s.configure("Card.TLabel", background=t["panel"], foreground=t["fg"])
        s.configure("CardHeading.TLabel", background=t["panel"], foreground=t["fg"], font=f["h2"])
        s.configure("FieldLabel.TLabel", background=t["panel"], foreground=t["muted"], font=f["small"])
        s.configure("Muted.TLabel", background=t["panel"], foreground=t["muted"])
        s.configure("Hint.TLabel", background=t["panel"], foreground=t["muted"], font=f["small"])
        s.configure("HintOk.TLabel", background=t["panel"], foreground=t["ok"], font=f["small"])
        s.configure("HintWarn.TLabel", background=t["panel"], foreground=t["warn"], font=f["small"])
        s.configure("HintBad.TLabel", background=t["panel"], foreground=t["late"], font=f["small"])
        s.configure("CardTitle.TLabel", background=t["panel"], foreground=t["muted"], font=f["bold"])
        s.configure("CardValue.TLabel", background=t["panel"], foreground=t["fg"], font=f["stat"])
        s.configure("CardValueAlert.TLabel", background=t["panel"], foreground=t["late"], font=f["stat"])
        s.configure("CardHint.TLabel", background=t["panel"], foreground=t["muted"], font=f["small"])
        s.configure("Empty.TLabel", background=t["field"], foreground=t["muted"], font=f["base"])
        s.configure("Status.TLabel", foreground=t["muted"], font=f["small"])
        s.configure("StatusOk.TLabel", foreground=t["ok"], font=f["bold"])
        s.configure("StatusError.TLabel", foreground=t["late"], font=f["bold"])
        s.configure("Brand.TLabel", background=t["sidebar"], foreground="#ffffff", font=f["brand"])
        s.configure("BrandSub.TLabel", background=t["sidebar"], foreground=t["sidebar_muted"], font=f["small"])
        s.configure("Sidebar.TLabel", background=t["sidebar"], foreground=t["sidebar_muted"], font=f["small"])

        # ---- buttons ----
        s.configure("TButton", background=t["btn_hover"], foreground=t["fg"], bordercolor=t["border"],
                    lightcolor=t["btn_hover"], darkcolor=t["btn_hover"], font=f["bold"],
                    padding=(14, 7), borderwidth=1, relief="flat")
        s.map("TButton",
              background=[("pressed", t["border"]), ("active", t["border"])],
              lightcolor=[("pressed", t["border"]), ("active", t["border"])],
              darkcolor=[("pressed", t["border"]), ("active", t["border"])],
              bordercolor=[("focus", t["accent"]), ("active", t["accent"])])

        s.configure("Accent.TButton", background=t["accent"], foreground=t["accent_fg"],
                    bordercolor=t["accent"], lightcolor=t["accent"], darkcolor=t["accent"],
                    font=f["bold"], padding=(18, 8), borderwidth=0, relief="flat")
        s.map("Accent.TButton",
              background=[("active", t["accent_hover"]), ("pressed", t["accent_press"])],
              foreground=[("active", t["accent_fg"]), ("pressed", t["accent_fg"])])

        s.configure("Danger.TButton", background=t["late_bg"], foreground=t["late"],
                    bordercolor=t["late"], lightcolor=t["late_bg"], darkcolor=t["late_bg"],
                    font=f["bold"], padding=(14, 7), borderwidth=1, relief="flat")
        s.map("Danger.TButton",
              background=[("active", t["late"]), ("pressed", t["late"])],
              lightcolor=[("active", t["late"]), ("pressed", t["late"])],
              darkcolor=[("active", t["late"]), ("pressed", t["late"])],
              foreground=[("active", "#ffffff"), ("pressed", "#ffffff")],
              bordercolor=[("active", t["late"]), ("focus", t["late"])])

        nav_common = dict(borderwidth=0, relief="flat", anchor="w", padding=(18, 11),
                          bordercolor=t["sidebar"], lightcolor=t["sidebar"],
                          darkcolor=t["sidebar"], focuscolor=t["sidebar"])
        s.configure("Nav.TButton", background=t["sidebar"], foreground=t["sidebar_fg"],
                    font=f["nav"], **nav_common)
        s.map("Nav.TButton",
              background=[("active", t["sidebar_hover"]), ("pressed", t["sidebar_hover"])],
              foreground=[("active", "#ffffff")])
        s.configure("NavActive.TButton", background=t["sidebar_active"], foreground="#ffffff",
                    font=f["nav_bold"], **nav_common)
        s.map("NavActive.TButton",
              background=[("active", t["sidebar_active"]), ("pressed", t["sidebar_active"])],
              foreground=[("active", "#ffffff")])

        # ---- inputs ----
        for kind in ("TEntry", "TSpinbox", "TCombobox"):
            s.configure(kind, fieldbackground=t["field"], foreground=t["fg"],
                        insertcolor=t["fg"], arrowcolor=t["fg"], background=t["field"],
                        bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
                        selectbackground=t["select_bg"], selectforeground=t["select_fg"],
                        padding=(8, 6))
            s.map(kind, bordercolor=[("focus", t["accent"])],
                  lightcolor=[("focus", t["accent"])], darkcolor=[("focus", t["accent"])])
        s.map("TCombobox",
              fieldbackground=[("readonly", t["field"])],
              foreground=[("readonly", t["fg"])],
              selectbackground=[("readonly", t["field"])],
              selectforeground=[("readonly", t["fg"])])

        # ---- tables / scrollbars ----
        s.configure("Treeview", background=t["field"], fieldbackground=t["field"],
                    foreground=t["fg"], rowheight=30, bordercolor=t["border"],
                    lightcolor=t["border"], darkcolor=t["border"], borderwidth=0, font=f["base"])
        s.map("Treeview", background=[("selected", t["select_bg"])],
              foreground=[("selected", t["select_fg"])])
        s.configure("Treeview.Heading", background=t["heading"], foreground=t["muted"],
                    font=f["bold"], padding=(10, 8), relief="flat", borderwidth=0)
        s.map("Treeview.Heading", background=[("active", t["btn_hover"])],
              foreground=[("active", t["fg"])])
        s.configure("Vertical.TScrollbar", background=t["border"], troughcolor=t["panel"],
                    arrowcolor=t["fg"], bordercolor=t["panel"],
                    lightcolor=t["border"], darkcolor=t["border"], relief="flat")
        s.map("Vertical.TScrollbar",
              background=[("active", t["accent"]), ("!active", t["border"])],
              lightcolor=[("active", t["accent"]), ("!active", t["border"])],
              darkcolor=[("active", t["accent"]), ("!active", t["border"])])

        # ---- combobox drop-down lists are plain Tk widgets ----
        r = self.root
        r.option_add("*TCombobox*Listbox.background", t["field"])
        r.option_add("*TCombobox*Listbox.foreground", t["fg"])
        r.option_add("*TCombobox*Listbox.selectBackground", t["select_bg"])
        r.option_add("*TCombobox*Listbox.selectForeground", t["select_fg"])
        r.option_add("*TCombobox*Listbox.font", f["base"])

        self._restyle_widgets(self.root)

    # ------------------------------------------------------------------
    def _restyle_widgets(self, widget):
        """Walk the widget tree, refreshing combobox pop-downs and any widget
        that implements ``restyle``."""
        if isinstance(widget, ttk.Combobox):
            self._restyle_combobox(widget)
        hook = getattr(widget, "restyle", None)
        if callable(hook):
            hook(self)
        for child in widget.winfo_children():
            self._restyle_widgets(child)

    def _restyle_combobox(self, box):
        t, f = self.colors, self.fonts
        try:
            pop = self.root.tk.call("ttk::combobox::PopdownWindow", str(box))
            self.root.tk.call(
                f"{pop}.f.l", "configure",
                "-background", t["field"], "-foreground", t["fg"],
                "-selectbackground", t["select_bg"], "-selectforeground", t["select_fg"],
                "-font", f["base"],
            )
        except tk.TclError:
            pass
