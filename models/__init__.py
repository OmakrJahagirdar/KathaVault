"""Plain data objects shared by the database, service and GUI layers."""
from models.book import Book, BookSummary
from models.copy import Copy
from models.issue import Issue, IssueReceipt
from models.stats import DashboardStats

__all__ = ["Book", "BookSummary", "Copy", "Issue", "IssueReceipt", "DashboardStats"]
