"""Shared plumbing for every page: the application context and error handling."""
import logging
from dataclasses import dataclass
from tkinter import messagebox, ttk
from typing import Callable

from services.container import Services
from services.exceptions import DatabaseError, LibraryError, ValidationError

logger = logging.getLogger(__name__)


@dataclass
class AppContext:
    """What a page needs from the application window."""

    services: Services
    notify: Callable[[str, str], None]     # notify(message, level) - level: info|success|error
    refresh_all: Callable[[], None]


class BasePage(ttk.Frame):
    """Base class for pages.  Subclasses set ``title``/``subtitle`` and
    implement :meth:`refresh`."""

    title = ""
    subtitle = ""

    def __init__(self, parent, ctx: AppContext):
        super().__init__(parent, style="TFrame")
        self.ctx = ctx

    @property
    def services(self) -> Services:
        return self.ctx.services

    def refresh(self):  # pragma: no cover - overridden
        """Reload this page's data from the services."""

    # ---- error-handled execution ----
    def run(self, action, *, success=None, error_title="Action failed", refresh=True):
        """Run ``action``; show a friendly dialog on failure.

        Returns ``(ok, result)``.  On success an optional message (a string or
        a callable receiving the result) goes to the status bar and every page
        is refreshed.
        """
        parent = self.winfo_toplevel()
        try:
            result = action()
        except ValidationError as exc:
            messagebox.showwarning("Check your input", str(exc), parent=parent)
            return False, None
        except DatabaseError as exc:
            logger.exception("Database error")
            messagebox.showerror("Database error", str(exc), parent=parent)
            return False, None
        except LibraryError as exc:
            messagebox.showerror(error_title, str(exc), parent=parent)
            return False, None
        except Exception as exc:  # last line of defence - never crash the UI
            logger.exception("Unexpected error")
            messagebox.showerror(
                "Unexpected error",
                f"Something went wrong: {exc}\n\nDetails were written to library.log.",
                parent=parent,
            )
            return False, None

        if success:
            self.ctx.notify(success(result) if callable(success) else success, "success")
        if refresh:
            self.ctx.refresh_all()
        return True, result

    def load(self, loader, default):
        """Run a read-only loader used while refreshing; on failure report it
        in the status bar and return ``default`` so the UI keeps working."""
        try:
            return loader()
        except (LibraryError, DatabaseError) as exc:
            logger.exception("Could not load data")
            self.ctx.notify(f"Could not load data: {exc}", "error")
        except Exception:
            logger.exception("Unexpected error while loading data")
            self.ctx.notify("Could not load data - see library.log.", "error")
        return default

    def warn(self, title, message):
        messagebox.showwarning(title, message, parent=self.winfo_toplevel())
