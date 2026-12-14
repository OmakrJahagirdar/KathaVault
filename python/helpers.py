"""Shared date, sorting, formatting, and CSV helpers for KathaVault."""

import csv
import io
from datetime import date, timedelta

import config


def today() -> str:
    """Return today's local date in ISO yyyy-mm-dd format."""
    return date.today().isoformat()


def today_display() -> str:
    """Return a human-readable display string for today's date."""
    return date.today().strftime("%A, %d %B %Y")


def day_number(iso_date: str) -> int:
    """Convert an ISO yyyy-mm-dd date to an integer ordinal day."""
    return date.fromisoformat(iso_date).toordinal()


def add_days(iso_date: str, days: int) -> str:
    """Return an ISO date shifted by the given number of days."""
    return (date.fromisoformat(iso_date) + timedelta(days=days)).isoformat()


def is_issuable(issued: bool | int, condition: str) -> bool:
    """Return True if a physical copy is in the library and in lendable condition."""
    return (not bool(issued)) and (condition in config.ISSUABLE_CONDITIONS)


def serial_sort_key(serial_no: str) -> tuple:
    """Sort pure numeric serials first by integer value, then text serials."""
    text = str(serial_no)
    if text.isdigit():
        return (0, int(text), text)
    return (1, 0, text.lower())


def issue_payload(row: dict, now: str | None = None) -> dict:
    """Build the enriched issue dictionary expected by the frontend."""
    now = now or today()
    remaining = day_number(row["due_date"]) - day_number(now)
    overdue = max(-remaining, 0)
    if overdue > 0:
        status = f"OVERDUE {overdue}d"
    elif remaining == 0:
        status = "Due today"
    else:
        status = "On time"

    return {
        "issue_id": row["issue_id"],
        "copy_id": row["copy_id"],
        "serial_no": row["serial_no"],
        "title": row["title"],
        "borrower": row["borrower"],
        "issue_date": row["issue_date"],
        "days": row["days"],
        "due_date": row["due_date"],
        "return_date": row["return_date"],
        "days_overdue": overdue,
        "days_remaining": remaining,
        "status_text": status,
    }


def _safe_csv_cell(value):
    """Prefix spreadsheet-formula triggers so CSV exports stay safe in Excel."""
    if value is None:
        return ""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def to_csv(header: list[str], rows: list[list]) -> str:
    """Serialize header and rows into CRLF CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow([_safe_csv_cell(col) for col in header])
    for row in rows:
        writer.writerow([_safe_csv_cell(cell) for cell in row])
    return buf.getvalue()
