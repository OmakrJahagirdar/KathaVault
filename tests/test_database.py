import sqlite3
import unittest

from database import book_db, issue_db, settings_db
from database.db_connection import DatabaseError, DuplicateRecordError, get_connection
from tests.base import DatabaseTestCase


class SchemaTests(DatabaseTestCase):
    def test_tables_created(self):
        with get_connection() as conn:
            names = {r["name"] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"books", "copies", "issues", "settings"} <= names)

    def test_initialize_is_idempotent(self):
        from database.db_setup import initialize_database
        book_db.insert_book("1", "T", "A", "Other", 1, "Good")
        initialize_database()
        self.assertEqual(book_db.count_books(), 1)

    def test_foreign_keys_enforced(self):
        with self.assertRaises(DatabaseError):
            book_db.add_copies("no-such-book", 1, "Good")

    def test_check_constraint_on_condition(self):
        book_db.insert_book("1", "T", "A", "Other", 1, "Good")
        with self.assertRaises(DatabaseError):
            book_db.set_condition(1, "Shiny")


class BookDbTests(DatabaseTestCase):
    def test_insert_and_get(self):
        book_db.insert_book("A1", "Dune", "Herbert", "Fiction", 3, "Good")
        book = book_db.get_book("A1")
        self.assertEqual((book.title, book.author, book.book_type), ("Dune", "Herbert", "Fiction"))
        self.assertEqual(len(book_db.list_copies()), 3)

    def test_duplicate_serial_raises_and_rolls_back(self):
        book_db.insert_book("A1", "Dune", "Herbert", "Fiction", 2, "Good")
        with self.assertRaises(DuplicateRecordError):
            book_db.insert_book("A1", "Other", "Someone", "Fiction", 5, "Good")
        self.assertEqual(len(book_db.list_copies()), 2)   # nothing half-written

    def test_sql_injection_is_inert(self):
        evil = "x'); DROP TABLE books;--"
        book_db.insert_book(evil, evil, evil, "Other", 1, "Good")
        self.assertEqual(book_db.count_books(), 1)
        self.assertEqual(len(book_db.search_books(evil)), 1)

    def test_search_matches_all_fields_and_escapes_wildcards(self):
        book_db.insert_book("1", "Cosmos", "Carl Sagan", "Science", 1, "Good")
        book_db.insert_book("2", "100% Cotton", "Jane", "Other", 1, "Good")
        self.assertEqual(len(book_db.search_books("sagan")), 1)
        self.assertEqual(len(book_db.search_books("science")), 1)
        self.assertEqual(len(book_db.search_books("")), 2)
        self.assertEqual([b.serial_no for b in book_db.search_books("%")], ["2"])
        self.assertEqual(book_db.search_books("_"), [])

    def test_summary_counts(self):
        book_db.insert_book("1", "T", "A", "Other", 3, "Good")
        book_db.set_condition(1, "Damaged")
        issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        summary = book_db.get_book_summary("1")
        self.assertEqual((summary.total_copies, summary.issued_copies, summary.available_copies),
                         (3, 1, 1))

    def test_delete_removes_copies_and_history(self):
        book_db.insert_book("1", "T", "A", "Other", 2, "Good")
        issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        self.assertTrue(book_db.delete_book("1"))
        self.assertIsNone(book_db.get_book("1"))
        self.assertEqual(book_db.list_copies(), [])
        self.assertEqual(issue_db.list_active_issues(), [])
        self.assertFalse(book_db.delete_book("1"))

    def test_unknown_sort_key_falls_back(self):
        book_db.insert_book("1", "B", "A", "Other", 1, "Good")
        self.assertEqual(len(book_db.search_books("", "'; DROP TABLE books;--")), 1)


class IssueDbTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        book_db.insert_book("1", "T", "A", "Other", 1, "Good")

    def test_issue_marks_copy_issued_and_blocks_second_issue(self):
        self.assertIsNotNone(issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08"))
        self.assertIsNone(issue_db.create_issue("1", "Eve", "2026-01-01", 7, "2026-01-08"))

    def test_unissuable_conditions_are_skipped(self):
        book_db.set_condition(1, "Lost")
        self.assertIsNone(issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08"))

    def test_good_copies_are_issued_before_fair(self):
        book_db.add_copies("1", 1, "Fair")        # copy 2
        book_db.set_condition(1, "Fair")          # copy 1 is now Fair as well
        book_db.add_copies("1", 1, "Good")        # copy 3
        _issue_id, copy_id = issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        self.assertEqual(copy_id, 3)

    def test_return_updates_condition_and_frees_copy(self):
        issue_id, copy_id = issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        self.assertTrue(issue_db.return_issue(issue_id, "2026-01-05", "Damaged"))
        copy = book_db.get_copy(copy_id)
        self.assertEqual((copy.condition, copy.issued), ("Damaged", False))
        self.assertFalse(issue_db.return_issue(issue_id, "2026-01-06", "Good"))  # already returned

    def test_count_overdue(self):
        issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        self.assertEqual(issue_db.count_overdue("2026-01-08"), 0)   # due today is not overdue
        self.assertEqual(issue_db.count_overdue("2026-01-09"), 1)

    def test_single_active_issue_per_copy_index(self):
        issue_id, copy_id = issue_db.create_issue("1", "Bob", "2026-01-01", 7, "2026-01-08")
        self.assertTrue(issue_db.issue_exists(issue_id))
        self.assertFalse(issue_db.issue_exists(9999))
        with self.assertRaises(DuplicateRecordError):
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO issues (copy_id, borrower, issue_date, days, due_date) "
                    "VALUES (?, 'Eve', '2026-01-02', 7, '2026-01-09')",
                    (copy_id,),
                )
        issue_db.return_issue(issue_id, "2026-01-05", "Good")
        self.assertIsNotNone(issue_db.create_issue("1", "Eve", "2026-01-06", 7, "2026-01-13"))


class SettingsDbTests(DatabaseTestCase):
    def test_default_set_and_overwrite(self):
        self.assertEqual(settings_db.get_setting("theme", "dark"), "dark")
        settings_db.set_setting("theme", "light")
        settings_db.set_setting("theme", "dark")
        self.assertEqual(settings_db.get_setting("theme"), "dark")


class LegacyDatabaseTests(DatabaseTestCase):
    """A database created by the original single-file app must keep working."""

    def test_old_schema_is_compatible(self):
        from database import db_connection
        legacy = db_connection.get_database_path().with_name("legacy.db")
        conn = sqlite3.connect(legacy)
        conn.executescript("""
            CREATE TABLE books (serial_no TEXT PRIMARY KEY, title TEXT NOT NULL,
                                author TEXT NOT NULL, book_type TEXT NOT NULL DEFAULT 'Other');
            CREATE TABLE copies (copy_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                 serial_no TEXT NOT NULL REFERENCES books(serial_no),
                                 condition TEXT NOT NULL DEFAULT 'Good', issued INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE issues (issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                 copy_id INTEGER NOT NULL REFERENCES copies(copy_id),
                                 borrower TEXT NOT NULL, issue_date TEXT NOT NULL, days INTEGER NOT NULL,
                                 due_date TEXT NOT NULL, return_date TEXT);
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
            INSERT INTO books VALUES ('7', 'Old Book', 'Old Author', 'History');
            INSERT INTO copies (serial_no) VALUES ('7');
        """)
        conn.commit()
        conn.close()
        db_connection.set_database_path(legacy)
        from database.db_setup import initialize_database
        initialize_database()
        self.assertEqual(book_db.search_books("old")[0].title, "Old Book")
        self.assertIsNotNone(issue_db.create_issue("7", "Bob", "2026-01-01", 7, "2026-01-08"))


if __name__ == "__main__":
    unittest.main()
