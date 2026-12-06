import sys
import unittest
from pathlib import Path

_LIBRARY_ROOT = str(Path(__file__).resolve().parent.parent)
if _LIBRARY_ROOT not in sys.path:
    sys.path.insert(0, _LIBRARY_ROOT)

from services.container import Services
from services.exceptions import (BusinessRuleError, NotFoundError, ValidationError)
from tests.base import DatabaseTestCase


class ServiceTestCase(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.s = Services.create(today_fn=self.today)


class BookServiceTests(ServiceTestCase):
    def test_add_book_validates_and_cleans(self):
        book = self.s.books.add_book(" 5 ", " Dune ", " Herbert ", "", "2", "Good")
        self.assertEqual((book.serial_no, book.title, book.book_type), ("5", "Dune", "Other"))
        self.assertEqual(self.s.stats.get_stats().total_copies, 2)

    def test_add_book_rejects_bad_input(self):
        bad_calls = [
            ("", "T", "A", "Other", 1, "Good"),
            ("1", "", "A", "Other", 1, "Good"),
            ("1", "T", "", "Other", 1, "Good"),
            ("1", "T", "A", "Other", 0, "Good"),
            ("1", "T", "A", "Other", "many", "Good"),
            ("1", "T", "A", "Other", 1, "Mint"),
            ("1", "T", "A", "Bogus", 1, "Good"),
        ]
        for args in bad_calls:
            with self.assertRaises(ValidationError, msg=repr(args)):
                self.s.books.add_book(*args)
        self.assertEqual(self.s.stats.get_stats().total_books, 0)

    def test_duplicate_serial(self):
        self.s.books.add_book("1", "T", "A", "Other", 1, "Good")
        with self.assertRaises(BusinessRuleError):
            self.s.books.add_book("1", "T2", "A2", "Other", 1, "Good")

    def test_delete_blocked_while_issued(self):
        self.s.books.add_book("1", "T", "A", "Other", 2, "Good")
        self.s.issues.issue_book("1", "Bob", 7)
        with self.assertRaises(BusinessRuleError):
            self.s.books.delete_book("1")
        issue = self.s.issues.list_active_issues()[0]
        self.s.issues.return_book(issue.issue_id, "Good")
        self.assertEqual(self.s.books.delete_book("1").title, "T")

    def test_delete_missing(self):
        with self.assertRaises(NotFoundError):
            self.s.books.delete_book("nope")

    def test_sorting(self):
        for serial, title in (("10", "banana"), ("2", "Cherry"), ("1", "apple"), ("B-7", "Date")):
            self.s.books.add_book(serial, title, "A", "Other", 1, "Good")
        serials = lambda label: [b.serial_no for b in self.s.books.search_books("", label)]
        self.assertEqual(serials("Title (A-Z)"), ["1", "10", "2", "B-7"])
        self.assertEqual(serials("Title (Z-A)"), ["B-7", "2", "10", "1"])
        self.assertEqual(serials("Serial No. (Asc)"), ["1", "2", "10", "B-7"])      # numeric, not text
        self.assertEqual(serials("Serial No. (Desc)"), ["B-7", "10", "2", "1"])
        self.assertEqual(serials("not a real option"), ["1", "10", "2", "B-7"])     # default

    def test_availability_lookup(self):
        self.assertIsNone(self.s.books.get_availability("x"))
        self.assertIsNone(self.s.books.get_availability("  "))
        self.s.books.add_book("1", "T", "A", "Other", 2, "Good")
        self.assertEqual(self.s.books.get_availability("1").available_copies, 2)


class IssueServiceTests(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.s.books.add_book("1", "T", "A", "Other", 1, "Good")

    def test_due_date_calculation(self):
        receipt = self.s.issues.issue_book("1", "Bob", "14")
        self.assertEqual(receipt.due_date, "2026-01-29")
        self.assertEqual(self.s.issues.compute_due_date(30).isoformat(), "2026-02-14")

    def test_issue_validation_and_rules(self):
        with self.assertRaises(ValidationError):
            self.s.issues.issue_book("1", "", 7)
        with self.assertRaises(ValidationError):
            self.s.issues.issue_book("1", "Bob", 0)
        with self.assertRaises(ValidationError):
            self.s.issues.issue_book("1", "Bob", 91)
        with self.assertRaises(NotFoundError):
            self.s.issues.issue_book("404", "Bob", 7)
        self.s.issues.issue_book("1", "Bob", 7)
        with self.assertRaises(BusinessRuleError):
            self.s.issues.issue_book("1", "Eve", 7)     # only one copy

    def test_return_flow_and_condition_update(self):
        self.s.issues.issue_book("1", "Bob", 7)
        issue = self.s.issues.list_active_issues()[0]
        self.s.issues.return_book(issue.issue_id, "Damaged")
        self.assertEqual(self.s.issues.list_active_issues(), [])
        copy = self.s.copies.list_copies()[0]
        self.assertEqual((copy.condition, copy.issued), ("Damaged", False))
        with self.assertRaises(BusinessRuleError):
            self.s.issues.return_book(issue.issue_id, "Good")      # already returned
        with self.assertRaises(BusinessRuleError):
            self.s.issues.issue_book("1", "Eve", 7)                # damaged copy is not issuable

    def test_overdue_and_status(self):
        from services.container import Services
        self.s.issues.issue_book("1", "Bob", 7)       # due 2026-01-22
        issue = self.s.issues.list_active_issues()[0]
        self.assertEqual(self.s.issues.status_text(issue), "On time")

        def at(day):
            return Services.create(today_fn=lambda: self.TODAY.replace(day=day))

        self.assertEqual(at(22).issues.status_text(issue), "Due today")
        self.assertEqual(at(22).stats.get_stats().overdue_issues, 0)
        later = at(25)
        self.assertEqual(later.issues.status_text(issue), "OVERDUE 3d")
        self.assertEqual(later.stats.get_stats().overdue_issues, 1)
        self.assertEqual(len(later.issues.list_overdue()), 1)
        self.assertEqual(later.issues.list_due_soon(), [])
        self.assertEqual(len(at(20).issues.list_due_soon()), 1)

    def test_return_bad_ids(self):
        for bad in ("abc", 0, -3):
            with self.assertRaises(ValidationError):
                self.s.issues.return_book(bad, "Good")
        with self.assertRaises(NotFoundError):
            self.s.issues.return_book(9999, "Good")


class CopyServiceTests(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.s.books.add_book("1", "T", "A", "Other", 1, "Good")

    def test_update_condition(self):
        self.s.copies.update_condition(1, "Fair")
        self.assertEqual(self.s.copies.list_copies()[0].condition, "Fair")
        with self.assertRaises(ValidationError):
            self.s.copies.update_condition(1, "Broken")
        with self.assertRaises(NotFoundError):
            self.s.copies.update_condition(999, "Good")

    def test_add_copies(self):
        self.assertEqual(self.s.copies.add_copies("1", "3", "Fair"), 3)
        self.assertEqual(len(self.s.copies.list_copies()), 4)
        with self.assertRaises(NotFoundError):
            self.s.copies.add_copies("404", 1, "Good")
        with self.assertRaises(ValidationError):
            self.s.copies.add_copies("1", 0, "Good")


class StatsAndSettingsTests(ServiceTestCase):
    def test_dashboard_statistics(self):
        self.s.books.add_book("1", "A", "X", "Other", 3, "Good")
        self.s.books.add_book("2", "B", "Y", "Other", 2, "Good")
        self.s.copies.update_condition(5, "Lost")
        self.s.issues.issue_book("1", "Bob", 7)
        stats = self.s.stats.get_stats()
        self.assertEqual((stats.total_books, stats.total_copies, stats.issued_copies,
                          stats.available_copies, stats.overdue_issues), (2, 5, 1, 3, 0))

    def test_theme_persistence(self):
        self.assertEqual(self.s.settings.get_theme(), "dark")
        self.s.settings.set_theme("light")
        self.assertEqual(Services.create().settings.get_theme(), "light")
        with self.assertRaises(ValidationError):
            self.s.settings.set_theme("neon")

    def test_corrupt_theme_value_falls_back(self):
        from database import settings_db
        settings_db.set_setting("theme", "garbage")
        self.assertEqual(self.s.settings.get_theme(), "dark")


if __name__ == "__main__":
    unittest.main()
