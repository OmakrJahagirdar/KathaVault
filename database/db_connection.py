"""Database connection handling (SQLite for local/desktop, PostgreSQL for cloud).

Every database function opens a short-lived connection through
:func:`get_connection`, which

* enables foreign-key enforcement on SQLite (PostgreSQL enforces it by default),
* commits on success and rolls back on any error,
* adapts ``?`` placeholders and ``RETURNING`` clauses across SQLite and PostgreSQL,
* translates driver errors into :class:`DatabaseError` / :class:`DuplicateRecordError`.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import config


class DatabaseError(Exception):
    """Raised for any unrecoverable database problem."""


class DuplicateRecordError(DatabaseError):
    """Raised when a UNIQUE / PRIMARY KEY constraint is violated."""


_db_path = Path(config.DB_PATH)
_db_url = config.DATABASE_URL


def is_postgres() -> bool:
    """Return True when configured to connect to PostgreSQL."""
    return bool(_db_url)


def get_database_path():
    return _db_path


def set_database_path(path):
    """Point the application at a SQLite database file (used by tests)."""
    global _db_path, _db_url
    _db_path = Path(path)
    _db_url = ""


def set_database_url(url: str):
    """Point the application at a PostgreSQL database URL."""
    global _db_url
    url = (url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    _db_url = url


class _ConnectionWrapper:
    """Thin adapter offering a uniform API over sqlite3 and psycopg connections."""

    def __init__(self, conn, postgres: bool):
        self._conn = conn
        self.is_postgres = postgres

    def _adapt(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.is_postgres else sql

    def execute(self, sql: str, params=()):
        return self._conn.execute(self._adapt(sql), params)

    def executemany(self, sql: str, seq_of_params):
        adapted = self._adapt(sql)
        if not self.is_postgres:
            return self._conn.executemany(adapted, seq_of_params)
        with self._conn.cursor() as cur:
            cur.executemany(adapted, seq_of_params)

    def insert_returning_id(self, sql: str, params, id_column: str) -> int:
        if not self.is_postgres:
            cursor = self._conn.execute(sql, params)
            return cursor.lastrowid
        row = self._conn.execute(
            f"{self._adapt(sql)} RETURNING {id_column}", params
        ).fetchone()
        return row[id_column]


def _load_psycopg():
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise DatabaseError(
            "PostgreSQL URL is configured, but 'psycopg' is not installed. "
            "Run: pip install \"psycopg[binary]\""
        ) from exc
    return psycopg, dict_row


@contextmanager
def get_connection():
    """Yield a ready-to-use connection wrapper inside a transaction."""
    if is_postgres():
        psycopg, dict_row = _load_psycopg()
        try:
            conn = psycopg.connect(_db_url, row_factory=dict_row, connect_timeout=30)
        except psycopg.Error as exc:
            raise DatabaseError(f"Could not connect to PostgreSQL database: {exc}") from exc

        try:
            yield _ConnectionWrapper(conn, postgres=True)
            conn.commit()
        except psycopg.errors.UniqueViolation as exc:
            conn.rollback()
            raise DuplicateRecordError("A record with the same unique value already exists.") from exc
        except psycopg.IntegrityError as exc:
            conn.rollback()
            raise DatabaseError(f"Data integrity error: {exc}") from exc
        except psycopg.Error as exc:
            conn.rollback()
            raise DatabaseError(f"Database error: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    try:
        conn = sqlite3.connect(str(_db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
    except sqlite3.Error as exc:
        raise DatabaseError(f"Could not open database '{_db_path}': {exc}") from exc

    try:
        yield _ConnectionWrapper(conn, postgres=False)
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        message = str(exc).upper()
        if "UNIQUE" in message or "PRIMARY KEY" in message:
            raise DuplicateRecordError("A record with the same unique value already exists.") from exc
        raise DatabaseError(f"Data integrity error: {exc}") from exc
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"Database error: {exc}") from exc
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
