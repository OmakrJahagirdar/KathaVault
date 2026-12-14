"""Application configuration and domain constants for KathaVault."""

from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parent
BASE_DIR = PYTHON_DIR.parent
DB_PATH = BASE_DIR / "kathavault.db"

APP_NAME = "KathaVault"
APP_VERSION = "2.0.0"

HOST = "127.0.0.1"
PORT = 8000

CONDITIONS = ["Good", "Fair", "Damaged", "Lost"]
ISSUABLE_CONDITIONS = ["Good", "Fair"]
DEFAULT_CONDITION = "Good"

BOOK_TYPES = [
    "Fiction",
    "Non-Fiction",
    "Autobiography",
    "Biography",
    "History",
    "Science",
    "Poetry",
    "Other",
]
DEFAULT_BOOK_TYPE = "Other"

DEFAULT_LOAN_DAYS = 14
MIN_LOAN_DAYS = 1
MAX_LOAN_DAYS = 90
MAX_COPIES_PER_ACTION = 500
DUE_SOON_DAYS = 7

MAX_SERIAL_LENGTH = 50
MAX_TITLE_LENGTH = 200
MAX_AUTHOR_LENGTH = 120
MAX_BORROWER_LENGTH = 100

SORT_OPTIONS = {
    "Title (A-Z)": "title_asc",
    "Title (Z-A)": "title_desc",
    "Serial No. (Asc)": "serial_asc",
    "Serial No. (Desc)": "serial_desc",
}
DEFAULT_SORT = "Title (A-Z)"

THEME_NAMES = ["dark", "light"]
DEFAULT_THEME = "dark"
