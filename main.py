"""KathaVault - entry point.

Run with:  python main.py
"""
import logging
import sys

import config
from database.db_connection import DatabaseError
from database.db_setup import initialize_database

logger = logging.getLogger("library")


def configure_logging():
    handlers = [logging.StreamHandler()]
    try:
        handlers.append(logging.FileHandler(config.LOG_PATH, encoding="utf-8"))
    except OSError:
        pass  # read-only folder: console logging is enough
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        handlers=handlers,
    )


def _fatal(message):
    """Report a start-up failure in a dialog when possible, else on stderr."""
    print(message, file=sys.stderr)
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(config.APP_NAME, message)
        root.destroy()
    except Exception:
        pass


def main():
    configure_logging()

    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("Tkinter is not installed. On Debian/Ubuntu run: sudo apt install python3-tk",
              file=sys.stderr)
        return 1

    try:
        initialize_database()
    except DatabaseError as exc:
        logger.exception("Database initialisation failed")
        _fatal(f"The database could not be opened:\n\n{exc}")
        return 1

    from gui.main_window import MainWindow
    from services.container import Services

    app = MainWindow(Services.create())
    logger.info("Started %s v%s (database: %s)", config.APP_NAME, config.APP_VERSION, config.DB_PATH)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
