"""Dashboard statistics data object."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DashboardStats:
    total_books: int
    total_copies: int
    issued_copies: int
    available_copies: int
    overdue_issues: int
