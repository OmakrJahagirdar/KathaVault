"""Loan (issue) data objects with due-date logic."""
from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class Issue:
    """A loan of one copy to one borrower."""

    issue_id: int
    copy_id: int
    serial_no: str
    title: str
    borrower: str
    issue_date: str       # ISO yyyy-mm-dd
    days: int
    due_date: str         # ISO yyyy-mm-dd
    return_date: Optional[str] = None

    @property
    def due(self):
        return date.fromisoformat(self.due_date)

    def days_overdue(self, today):
        """Whole days past the due date (0 when not overdue)."""
        return max((today - self.due).days, 0)

    def days_remaining(self, today):
        """Days until due; negative when overdue."""
        return (self.due - today).days

    def is_overdue(self, today):
        return today > self.due

    def status_text(self, today):
        late = self.days_overdue(today)
        if late > 0:
            return f"OVERDUE {late}d"
        if late == 0 and self.days_remaining(today) == 0:
            return "Due today"
        return "On time"


@dataclass(frozen=True)
class IssueReceipt:
    """Result of successfully issuing a book."""

    issue_id: int
    copy_id: int
    serial_no: str
    borrower: str
    due_date: str
