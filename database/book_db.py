"""SQL for books and their physical copies."""
from typing import List, Optional, Tuple

import config
from database.db_connection import get_connection, is_postgres
from models import Book, BookSummary, Copy, DashboardStats

_ISSUABLE_PLACEHOLDERS = ",".join("?" for _ in config.ISSUABLE_CONDITIONS)

# Whitelisted ORDER BY clauses.  Callers pass a *key*, never raw SQL.
ORDER_BY = {
    "title_asc": "LOWER(b.title) ASC, b.serial_no ASC",
    "title_desc": "LOWER(b.title) DESC, b.serial_no ASC",
    "serial_asc": "b.serial_no ASC",
    "serial_desc": "b.serial_no DESC",
}

_SUMMARY_SELECT = (
    "SELECT b.serial_no, b.title, b.author, b.book_type, "
    "       COUNT(c.copy_id) AS total_copies, "
    "       COALESCE(SUM(c.issued), 0) AS issued_copies, "
    "       COALESCE(SUM(CASE WHEN c.issued = 0 AND c.condition IN ("
    + _ISSUABLE_PLACEHOLDERS
    + ") THEN 1 ELSE 0 END), 0) AS available_copies "
    "FROM books b LEFT JOIN copies c ON c.serial_no = b.serial_no "
)


def _like(text):
    """Build a LIKE pattern, escaping the wildcard characters in user input."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _summary(row):
    return BookSummary(
        serial_no=row["serial_no"],
        title=row["title"],
        author=row["author"],
        book_type=row["book_type"],
        total_copies=row["total_copies"],
        issued_copies=row["issued_copies"],
        available_copies=row["available_copies"],
    )


def _copy(row):
    return Copy(
        copy_id=row["copy_id"],
        serial_no=row["serial_no"],
        title=row["title"],
        condition=row["condition"],
        issued=bool(row["issued"]),
    )


# Books

def insert_book(serial_no, title, author, book_type, copies, condition):
    """Insert a book and its copies in one transaction.

    Raises DuplicateRecordError if the serial number already exists.
    """
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO books (serial_no, title, author, book_type) VALUES (?, ?, ?, ?)",
            (serial_no, title, author, book_type),
        )
        conn.executemany(
            "INSERT INTO copies (serial_no, condition) VALUES (?, ?)",
            [(serial_no, condition)] * copies,
        )


def get_book(serial_no) -> Optional[Book]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT serial_no, title, author, book_type FROM books WHERE serial_no = ?",
            (serial_no,),
        ).fetchone()
    if row is None:
        return None
    return Book(row["serial_no"], row["title"], row["author"], row["book_type"])


def delete_book(serial_no) -> bool:
    """Delete a book, its copies and their issue history.  Returns True if deleted."""
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM issues WHERE copy_id IN (SELECT copy_id FROM copies WHERE serial_no = ?)",
            (serial_no,),
        )
        conn.execute("DELETE FROM copies WHERE serial_no = ?", (serial_no,))
        cursor = conn.execute("DELETE FROM books WHERE serial_no = ?", (serial_no,))
        return cursor.rowcount > 0


def count_issued_copies(serial_no) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM copies WHERE serial_no = ? AND issued = 1",
            (serial_no,),
        ).fetchone()
    return row["n"]


def search_books(text="", order_key="title_asc") -> List[BookSummary]:
    """Search serial no., title, author and type (case-insensitive)."""
    order_sql = ORDER_BY.get(order_key, ORDER_BY["title_asc"])
    if text:
        like = _like(text)
        op = "ILIKE" if is_postgres() else "LIKE"
        where_sql = (
            f"WHERE b.serial_no {op} ? ESCAPE '\\' OR b.title {op} ? ESCAPE '\\' "
            f"   OR b.author {op} ? ESCAPE '\\' OR b.book_type {op} ? ESCAPE '\\' "
        )
        params = (*config.ISSUABLE_CONDITIONS, like, like, like, like)
    else:
        where_sql = ""
        params = config.ISSUABLE_CONDITIONS
    sql = _SUMMARY_SELECT + where_sql + "GROUP BY b.serial_no ORDER BY " + order_sql
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_summary(r) for r in rows]


def get_book_summary(serial_no) -> Optional[BookSummary]:
    sql = _SUMMARY_SELECT + "WHERE b.serial_no = ? GROUP BY b.serial_no"
    with get_connection() as conn:
        row = conn.execute(sql, (*config.ISSUABLE_CONDITIONS, serial_no)).fetchone()
    return _summary(row) if row else None


# --------------------------------------------------------------------------
# Copies
# --------------------------------------------------------------------------
def add_copies(serial_no, count, condition):
    with get_connection() as conn:
        conn.executemany(
            "INSERT INTO copies (serial_no, condition) VALUES (?, ?)",
            [(serial_no, condition)] * count,
        )


def list_copies() -> List[Copy]:
    sql = (
        "SELECT c.copy_id, b.serial_no, b.title, c.condition, c.issued "
        "FROM copies c JOIN books b ON b.serial_no = c.serial_no "
        "ORDER BY LOWER(b.title), c.copy_id"
    )
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    return [_copy(r) for r in rows]


def get_copy(copy_id) -> Optional[Copy]:
    sql = (
        "SELECT c.copy_id, b.serial_no, b.title, c.condition, c.issued "
        "FROM copies c JOIN books b ON b.serial_no = c.serial_no WHERE c.copy_id = ?"
    )
    with get_connection() as conn:
        row = conn.execute(sql, (copy_id,)).fetchone()
    return _copy(row) if row else None


def set_condition(copy_id, condition) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE copies SET condition = ? WHERE copy_id = ?", (condition, copy_id)
        )
        return cursor.rowcount > 0


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------
_COPIES_COUNTS_SQL = (
    "SELECT COUNT(*) AS total, "
    "       COALESCE(SUM(issued), 0) AS issued, "
    "       COALESCE(SUM(CASE WHEN issued = 0 AND condition IN ("
    + _ISSUABLE_PLACEHOLDERS
    + ") THEN 1 ELSE 0 END), 0) AS available "
    "FROM copies"
)


def count_books() -> int:
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM books").fetchone()["n"]


def count_copies() -> Tuple[int, int, int]:
    """Return (total copies, issued copies, available copies)."""
    with get_connection() as conn:
        row = conn.execute(_COPIES_COUNTS_SQL, config.ISSUABLE_CONDITIONS).fetchone()
    return row["total"], row["issued"], row["available"]


def get_dashboard_stats(today_iso) -> DashboardStats:
    """Read all dashboard counts in a single database transaction snapshot."""
    with get_connection() as conn:
        total_books = conn.execute("SELECT COUNT(*) AS n FROM books").fetchone()["n"]
        copies_row = conn.execute(_COPIES_COUNTS_SQL, config.ISSUABLE_CONDITIONS).fetchone()
        overdue = conn.execute(
            "SELECT COUNT(*) AS n FROM issues WHERE return_date IS NULL AND due_date < ?",
            (today_iso,),
        ).fetchone()["n"]
    return DashboardStats(
        total_books=total_books,
        total_copies=copies_row["total"],
        issued_copies=copies_row["issued"],
        available_copies=copies_row["available"],
        overdue_issues=overdue,
    )
