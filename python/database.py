"""SQLite connection management and schema initialization for KathaVault."""

from contextlib import contextmanager
import sqlite3
from pathlib import Path

import config

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS books (
    serial_no TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    book_type TEXT NOT NULL DEFAULT 'Other'
);

CREATE TABLE IF NOT EXISTS copies (
    copy_id INTEGER PRIMARY KEY AUTOINCREMENT,
    serial_no TEXT NOT NULL,
    condition TEXT NOT NULL DEFAULT 'Good',
    issued INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (serial_no) REFERENCES books(serial_no) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    copy_id INTEGER NOT NULL,
    borrower TEXT NOT NULL,
    issue_date TEXT NOT NULL,
    days INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    return_date TEXT,
    FOREIGN KEY (copy_id) REFERENCES copies(copy_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_copies_serial_no ON copies(serial_no);
CREATE INDEX IF NOT EXISTS idx_issues_copy_id ON issues(copy_id);
CREATE INDEX IF NOT EXISTS idx_issues_return_date ON issues(return_date);
"""


def init_db(db_path: Path | str | None = None) -> None:
    """Create database tables and indexes if they do not exist."""
    target = config.DB_PATH if db_path is None else db_path
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_connection(db_path: Path | str | None = None):
    """Yield a transactional SQLite connection with foreign keys enabled."""
    target = config.DB_PATH if db_path is None else db_path
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
