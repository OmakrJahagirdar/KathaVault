"""Main application window: sidebar navigation, header, page host, status bar."""
import tkinter as tk
from tkinter import ttk

import config
from gui.base_page import AppContext
from gui.books_page import BooksPage
from gui.copies_page import CopiesPage
from gui.dashboard import DashboardPage
from gui.issue_return_page import IssueReturnPage
from gui.themes import ThemeManager
from services.container import Services
from services.exceptions import DatabaseError

# key, sidebar label, icon glyph, page class
PAGES = (
    ("dashboard", "Dashboard", "▣", DashboardPage),
    ("books", "Books", "▥", BooksPage),
    ("issue", "Issue / Return", "▤", IssueReturnPage),
    ("copies", "Copies & Condition", "▦", CopiesPage),
)

STATUS_TIMEOUT_MS = 6000


class MainWindow(tk.Tk):
    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        self.title(config.APP_NAME)
        self.minsize(1180, 680)
        self._center(1240, 780)

        self.theme = ThemeManager(self, services.settings.get_theme())
        self.pages = {}
        self.nav_buttons = {}
        self.current_key = None
        self._status_job = None

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_content()

        ctx = AppContext(services=services, notify=self.notify, refresh_all=self.refresh_all)
        for key, _label, _icon, page_cls in PAGES:
            page = page_cls(self.page_host, ctx)
            page.grid(row=0, column=0, sticky="nsew")
            page.grid_remove()
            self.pages[key] = page

        self.apply_theme(self.theme.name)
        self.show_page("dashboard")
        self.refresh_all()

        for index, (key, *_rest) in enumerate(PAGES, start=1):
            self.bind(f"<Control-Key-{index}>", lambda _e, k=key: self.show_page(k))

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _center(self, width, height):
        width = min(width, self.winfo_screenwidth() - 40)
        height = min(height, self.winfo_screenheight() - 80)
        x = max((self.winfo_screenwidth() - width) // 2, 0)
        y = max((self.winfo_screenheight() - height) // 3, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_sidebar(self):
        side = ttk.Frame(self, style="Sidebar.TFrame", width=236)
        side.grid(row=0, column=0, sticky="ns")
        side.pack_propagate(False)

        brand = ttk.Frame(side, style="Sidebar.TFrame", padding=(22, 26, 22, 22))
        brand.pack(fill="x")
        ttk.Label(brand, text=config.APP_SHORT_NAME, style="Brand.TLabel").pack(anchor="w")

        nav = ttk.Frame(side, style="Sidebar.TFrame", padding=(10, 0))
        nav.pack(fill="x")
        for index, (key, label, icon, _cls) in enumerate(PAGES, start=1):
            button = ttk.Button(nav, text=f"{icon}   {label}", style="Nav.TButton", cursor="hand2",
                                command=lambda k=key: self.show_page(k))
            button.pack(fill="x", pady=2)
            self.nav_buttons[key] = button

        footer = ttk.Frame(side, style="Sidebar.TFrame", padding=(10, 10, 10, 18))
        footer.pack(side="bottom", fill="x")
        self.theme_button = ttk.Button(footer, style="Nav.TButton", cursor="hand2",
                                       command=self.toggle_theme)
        self.theme_button.pack(fill="x")
        ttk.Label(footer, text=f"v{config.APP_VERSION}  ·  Ctrl+1–{len(PAGES)} to switch pages",
                  style="Sidebar.TLabel", padding=(18, 8, 0, 0)).pack(anchor="w")

    def _build_content(self):
        content = ttk.Frame(self, padding=(30, 26, 30, 8))
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        header = ttk.Frame(content)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        header.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(header, text="", style="Title.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.subtitle_label = ttk.Label(header, text="", style="Subtitle.TLabel")
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.date_label = ttk.Label(header, style="Date.TLabel")
        self.date_label.grid(row=0, column=1, rowspan=2, sticky="e")

        self.page_host = ttk.Frame(content)
        self.page_host.grid(row=1, column=0, sticky="nsew")
        self.page_host.columnconfigure(0, weight=1)
        self.page_host.rowconfigure(0, weight=1)

        self.status_label = ttk.Label(content, text="Ready", style="Status.TLabel", padding=(0, 8))
        self.status_label.grid(row=2, column=0, sticky="w")

    # ------------------------------------------------------------------
    # Navigation / refresh / status
    # ------------------------------------------------------------------
    def show_page(self, key):
        if key not in self.pages:
            return
        if self.current_key is not None:
            self.pages[self.current_key].grid_remove()
            self.nav_buttons[self.current_key].configure(style="Nav.TButton")
        self.current_key = key
        page = self.pages[key]
        page.grid()
        self.nav_buttons[key].configure(style="NavActive.TButton")
        self.title_label.configure(text=page.title)
        self.subtitle_label.configure(text=page.subtitle)
        self.date_label.configure(text=self.services.issues.today.strftime("%A, %d %B %Y"))
        page.refresh()

    def refresh_all(self):
        for page in self.pages.values():
            page.refresh()

    def notify(self, message, level="info"):
        style = {"success": "StatusOk.TLabel", "error": "StatusError.TLabel"}.get(level, "Status.TLabel")
        self.status_label.configure(text=message, style=style)
        if self._status_job is not None:
            self.after_cancel(self._status_job)
        self._status_job = self.after(STATUS_TIMEOUT_MS, self._clear_status)

    def _clear_status(self):
        self._status_job = None
        self.status_label.configure(text="Ready", style="Status.TLabel")

    # ------------------------------------------------------------------
    # Theme
    # ------------------------------------------------------------------
    def apply_theme(self, name):
        self.theme.apply(name)
        # Button label shows the theme you would switch *to*.
        self.theme_button.configure(
            text="☀   Light mode" if self.theme.name == "dark" else "☾   Dark mode")

    def toggle_theme(self):
        new = "light" if self.theme.name == "dark" else "dark"
        self.apply_theme(new)
        try:
            self.services.settings.set_theme(new)
        except DatabaseError as exc:
            self.notify(f"Theme changed, but it could not be saved: {exc}", "error")
