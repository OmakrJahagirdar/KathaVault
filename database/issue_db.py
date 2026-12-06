"""SQL for loans (issue / return)."""
from typing import List, Optional, Tuple

import config
from database.db_connection import get_connection, is_postgres
from models import Issue

_ISSUABLE_PLACEHOLDERS = ",".join("?" for _ in config.ISSUABLE_CONDITIONS)


def create_issue(serial_no, borrower, issue_date, days, due_date) -> Optional[Tuple[int, int]]:
    """Issue one available copy of ``serial_no`` atomically.

    Returns ``(issue_id, copy_id)``, or ``None`` if no copy is available.
    Copies in "Good" condition are handed out before "Fair" ones.
    """
    lock_sql = " FOR UPDATE SKIP LOCKED" if is_postgres() else ""
    with get_connection() as conn:
        copy = conn.execute(
            "SELECT copy_id FROM copies "
            "WHERE serial_no = ? AND issued = 0 AND condition IN (" + _ISSUABLE_PLACEHOLDERS + ") "
            "ORDER BY CASE condition WHEN 'Good' THEN 0 ELSE 1 END, copy_id LIMIT 1" + lock_sql,
            (serial_no, *config.ISSUABLE_CONDITIONS),
        ).fetchone()
        if copy is None:
            return None
        copy_id = copy["copy_id"]
        issue_id = conn.insert_returning_id(
            "INSERT INTO issues (copy_id, borrower, issue_date, days, due_date) "
            "VALUES (?, ?, ?, ?, ?)",
            (copy_id, borrower, issue_date, days, due_date),
            "issue_id",
        )
        conn.execute("UPDATE copies SET issued = 1 WHERE copy_id = ?", (copy_id,))
        return issue_id, copy_id


def return_issue(issue_id, return_date, condition) -> bool:
    """Mark a loan as returned and record the copy's condition.

    Returns False if the loan does not exist or was already returned.
    """
    with get_connection() as conn:
        row = conn.execute(
            "SELECT copy_id FROM issues WHERE issue_id = ? AND return_date IS NULL",
            (issue_id,),
        ).fetchone()
        if row is None:
            return False
        conn.execute("UPDATE issues SET return_date = ? WHERE issue_id = ?", (return_date, issue_id))
        conn.execute(
            "UPDATE copies SET issued = 0, condition = ? WHERE copy_id = ?",
            (condition, row["copy_id"]),
        )
        return True


def list_active_issues() -> List[Issue]:
    sql = (
        "SELECT i.issue_id, c.copy_id, b.serial_no, b.title, i.borrower, "
        "       i.issue_date, i.days, i.due_date, i.return_date "
        "FROM issues i "
        "JOIN copies c ON c.copy_id = i.copy_id "
        "JOIN books  b ON b.serial_no = c.serial_no "
        "WHERE i.return_date IS NULL ORDER BY i.due_date, i.issue_id"
    )
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    return [
        Issue(
            issue_id=r["issue_id"],
            copy_id=r["copy_id"],
            serial_no=r["serial_no"],
            title=r["title"],
            borrower=r["borrower"],
            issue_date=r["issue_date"],
            days=r["days"],
            due_date=r["due_date"],
            return_date=r["return_date"],
        )
        for r in rows
    ]


def issue_exists(issue_id) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM issues WHERE issue_id = ?", (issue_id,)
        ).fetchone()
    return row is not None


def count_overdue(today_iso) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM issues WHERE return_date IS NULL AND due_date < ?",
            (today_iso,),
        ).fetchone()
    return row["n"]


def list_history(text="", status="all") -> List[Issue]:
    """Every loan ever made (active and returned), newest first, optionally filtered."""
    sql = (
        "SELECT i.issue_id, c.copy_id, b.serial_no, b.title, i.borrower, "
        "       i.issue_date, i.days, i.due_date, i.return_date "
        "FROM issues i JOIN copies c ON c.copy_id = i.copy_id "
        "JOIN books b ON b.serial_no = c.serial_no WHERE 1 = 1 "
    )
    params = []
    if status == "active":
        sql += "AND i.return_date IS NULL "
    elif status == "returned":
        sql += "AND i.return_date IS NOT NULL "
    if text:
        op = "ILIKE" if is_postgres() else "LIKE"
        like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += f"AND (i.borrower {op} ? ESCAPE '\\' OR b.title {op} ? ESCAPE '\\' OR b.serial_no {op} ? ESCAPE '\\') "
        params = [like, like, like]
    sql += "ORDER BY i.issue_id DESC LIMIT 1000"
    with get_connection() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [Issue(r["issue_id"], r["copy_id"], r["serial_no"], r["title"], r["borrower"],
                  r["issue_date"], r["days"], r["due_date"], r["return_date"]) for r in rows]
