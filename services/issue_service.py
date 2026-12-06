"""Business logic for issuing and returning books."""
from datetime import date, timedelta
from typing import Callable, List

import config
from database import book_db, issue_db
from models import Issue, IssueReceipt
from services import validators as v
from services.exceptions import BusinessRuleError, NotFoundError


class IssueService:
    def __init__(self, today_fn: Callable[[], date] = date.today):
        self._today_fn = today_fn

    @property
    def today(self) -> date:
        return self._today_fn()

    def compute_due_date(self, days) -> date:
        """Due date for a loan of ``days`` days starting today."""
        return self.today + timedelta(days=v.validate_loan_days(days))

    def issue_book(self, serial_no, borrower, days) -> IssueReceipt:
        serial_no = v.validate_serial_no(serial_no)
        borrower = v.validate_borrower(borrower)
        days = v.validate_loan_days(days)

        if book_db.get_book(serial_no) is None:
            raise NotFoundError("No book with that serial no.")

        today = self.today
        due = today + timedelta(days=days)
        result = issue_db.create_issue(serial_no, borrower, today.isoformat(), days, due.isoformat())
        if result is None:
            raise BusinessRuleError("No copy of this book is available right now.")
        issue_id, copy_id = result
        return IssueReceipt(issue_id, copy_id, serial_no, borrower, due.isoformat())

    def return_book(self, issue_id, condition) -> None:
        issue_id = v.validate_record_id(issue_id, "Issue ID")
        condition = v.validate_condition(condition)
        if not issue_db.return_issue(issue_id, self.today.isoformat(), condition):
            if not issue_db.issue_exists(issue_id):
                raise NotFoundError(f"No issue with ID {issue_id}.")
            raise BusinessRuleError("This issue is already returned.")

    def list_active_issues(self) -> List[Issue]:
        return issue_db.list_active_issues()

    def list_overdue(self) -> List[Issue]:
        today = self.today
        return [i for i in issue_db.list_active_issues() if i.is_overdue(today)]

    def list_due_soon(self, within_days=config.DUE_SOON_DAYS) -> List[Issue]:
        """Active loans that are not yet overdue but fall due within ``within_days``."""
        today = self.today
        return [
            i for i in issue_db.list_active_issues()
            if 0 <= i.days_remaining(today) <= within_days
        ]

    def status_text(self, issue: Issue) -> str:
        return issue.status_text(self.today)

    def list_history(self, text="", status="all"):
        if status not in ("all", "active", "returned"):
            status = "all"
        return issue_db.list_history((text or "").strip()[:100], status)
