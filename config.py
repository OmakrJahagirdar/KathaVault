"""Central configuration: paths, constants and domain vocabularies.

Nothing in this module imports from the rest of the application, so every
layer (database, services, GUI, tests) can safely import it.
"""
import os
from pathlib import Path

# --------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------
APP_NAME = "KathaVault"
APP_SHORT_NAME = "KathaVault"
APP_VERSION = "2.0.0"

# --------------------------------------------------------------------------
# Paths & Database
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
# The SQLite database location can be overridden with the LIBRARY_DB environment
# variable (handy for demos and automated tests).
DB_PATH = Path(os.environ.get("LIBRARY_DB", BASE_DIR / "library.db"))
# When a PostgreSQL connection URL is provided (e.g. on Render via DATABASE_URL
# or POSTGRES_URL), the database layer uses PostgreSQL instead of local SQLite.
_RAW_DB_URL = (
    os.environ.get("DATABASE_URL")
    or os.environ.get("POSTGRES_URL")
    or os.environ.get("POSTGRES_URL_NON_POOLING")
    or ""
).strip()
if _RAW_DB_URL.startswith("postgres://"):
    _RAW_DB_URL = "postgresql://" + _RAW_DB_URL[len("postgres://"):]
DATABASE_URL = _RAW_DB_URL
LOG_PATH = BASE_DIR / "library.log"

# --------------------------------------------------------------------------
# Domain vocabularies
# --------------------------------------------------------------------------
CONDITIONS = ("Good", "Fair", "Damaged", "Lost")
ISSUABLE_CONDITIONS = ("Good", "Fair")
DEFAULT_CONDITION = "Good"

BOOK_TYPES = (
    "Fiction",
    "Non-Fiction",
    "Autobiography",
    "Biography",
    "History",
    "Science",
    "Poetry",
    "Other",
)
DEFAULT_BOOK_TYPE = "Other"

# --------------------------------------------------------------------------
# Business rules / validation limits
# --------------------------------------------------------------------------
DEFAULT_LOAN_DAYS = 14
MIN_LOAN_DAYS = 1
MAX_LOAN_DAYS = 90
MAX_COPIES_PER_ACTION = 500
DUE_SOON_DAYS = 7

MAX_SERIAL_LENGTH = 50
MAX_TITLE_LENGTH = 200
MAX_AUTHOR_LENGTH = 120
MAX_BORROWER_LENGTH = 100

# --------------------------------------------------------------------------
# Sorting.  Labels are shown in the UI; the values are keys understood by
# database.book_db (the database layer never interpolates user input).
# --------------------------------------------------------------------------
SORT_OPTIONS = {
    "Title (A-Z)": "title_asc",
    "Title (Z-A)": "title_desc",
    "Serial No. (Asc)": "serial_asc",
    "Serial No. (Desc)": "serial_desc",
}
DEFAULT_SORT = "Title (A-Z)"

# --------------------------------------------------------------------------
# Settings / themes
# --------------------------------------------------------------------------
THEME_NAMES = ("dark", "light")
DEFAULT_THEME = "dark"
THEME_SETTING_KEY = "theme"
