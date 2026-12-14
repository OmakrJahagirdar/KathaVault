"""Database connection management and schema initialization (SQLite & PostgreSQL)."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

import config

SQLITE_SCHEMA_SQL = """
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

POSTGRES_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS books (
        serial_no TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        book_type TEXT NOT NULL DEFAULT 'Other'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS copies (
        copy_id SERIAL PRIMARY KEY,
        serial_no TEXT NOT NULL REFERENCES books(serial_no) ON DELETE CASCADE,
        condition TEXT NOT NULL DEFAULT 'Good',
        issued INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS issues (
        issue_id SERIAL PRIMARY KEY,
        copy_id INTEGER NOT NULL REFERENCES copies(copy_id) ON DELETE CASCADE,
        borrower TEXT NOT NULL,
        issue_date TEXT NOT NULL,
        days INTEGER NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_copies_serial_no ON copies(serial_no)",
    "CREATE INDEX IF NOT EXISTS idx_issues_copy_id ON issues(copy_id)",
    "CREATE INDEX IF NOT EXISTS idx_issues_return_date ON issues(return_date)",
]

_INITIALIZED_TARGET: str | None = None


class _CursorWrapper:
    """Normalizes sqlite3 and psycopg cursor results to plain dicts."""

    def __init__(self, cursor, is_postgres: bool):
        self._cursor = cursor
        self._is_postgres = is_postgres

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def lastrowid(self) -> int:
        return self._cursor.lastrowid

    def _to_dict(self, row):
        if row is None:
            return None
        if not self._is_postgres:
            return dict(row)
        cols = [desc[0] for desc in self._cursor.description]
        return dict(zip(cols, row))

    def fetchone(self):
        return self._to_dict(self._cursor.fetchone())

    def fetchall(self):
        rows = self._cursor.fetchall()
        if not self._is_postgres:
            return [dict(r) for r in rows]
        if not rows:
            return []
        cols = [desc[0] for desc in self._cursor.description]
        return [dict(zip(cols, r)) for r in rows]


class _ConnectionWrapper:
    """Unified query interface over SQLite (?) and PostgreSQL (%s)."""

    def __init__(self, raw_conn, is_postgres: bool):
        self._conn = raw_conn
        self.is_postgres = is_postgres

    def _adapt_sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.is_postgres else sql

    def execute(self, sql: str, params=()) -> _CursorWrapper:
        cur = self._conn.cursor()
        cur.execute(self._adapt_sql(sql), params)
        return _CursorWrapper(cur, self.is_postgres)

    def executemany(self, sql: str, seq_of_params) -> None:
        if not seq_of_params:
            return
        cur = self._conn.cursor()
        cur.executemany(self._adapt_sql(sql), seq_of_params)

    def insert_returning_id(self, sql: str, params, id_col: str) -> int:
        if self.is_postgres:
            cur = self._conn.cursor()
            cur.execute(self._adapt_sql(f"{sql} RETURNING {id_col}"), params)
            return int(cur.fetchone()[0])
        cur = self._conn.cursor()
        cur.execute(sql, params)
        return int(cur.lastrowid)


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _connect_postgres(url: str):
    import psycopg

    return psycopg.connect(_normalize_pg_url(url))


def init_db(db_path: Path | str | None = None) -> None:
    """Create database tables and indexes if they do not exist."""
    global _INITIALIZED_TARGET
    pg_url = config.get_database_url()
    if pg_url:
        conn = _connect_postgres(pg_url)
        try:
            with conn.cursor() as cur:
                for stmt in POSTGRES_STATEMENTS:
                    cur.execute(stmt)
            conn.commit()
            _INITIALIZED_TARGET = f"pg:{pg_url}"
        finally:
            conn.close()
        return

    target = config.DB_PATH if db_path is None else Path(db_path)
    conn = sqlite3.connect(target)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SQLITE_SCHEMA_SQL)
        conn.commit()
        _INITIALIZED_TARGET = f"sqlite:{target}"
    finally:
        conn.close()


def ensure_initialized(db_path: Path | str | None = None) -> None:
    """Initialize schema once per configured database target."""
    pg_url = config.get_database_url()
    target_key = f"pg:{pg_url}" if pg_url else f"sqlite:{config.DB_PATH if db_path is None else Path(db_path)}"
    if _INITIALIZED_TARGET != target_key:
        init_db(db_path)


@contextmanager
def get_connection(db_path: Path | str | None = None):
    """Yield a transactional database wrapper for SQLite or PostgreSQL."""
    ensure_initialized(db_path)
    pg_url = config.get_database_url()
    if pg_url:
        raw_conn = _connect_postgres(pg_url)
        try:
            yield _ConnectionWrapper(raw_conn, is_postgres=True)
            raw_conn.commit()
        except Exception:
            raw_conn.rollback()
            raise
        finally:
            raw_conn.close()
        return

    target = config.DB_PATH if db_path is None else db_path
    raw_conn = sqlite3.connect(target)
    raw_conn.row_factory = sqlite3.Row
    raw_conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield _ConnectionWrapper(raw_conn, is_postgres=False)
        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()
