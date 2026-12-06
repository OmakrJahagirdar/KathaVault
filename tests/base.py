"""Shared test fixture: every test gets its own throw-away SQLite file."""
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from database import db_connection
from database.db_setup import initialize_database


class DatabaseTestCase(unittest.TestCase):
    #: A fixed "today" keeps due-date and overdue assertions deterministic.
    TODAY = date(2026, 1, 15)

    def today(self):
        return self.TODAY

    def setUp(self):
        self._original_path = db_connection.get_database_path()
        self._tmp = tempfile.mkdtemp(prefix="library-test-")
        db_connection.set_database_path(Path(self._tmp) / "test.db")
        initialize_database()

    def tearDown(self):
        db_connection.set_database_path(self._original_path)
        shutil.rmtree(self._tmp, ignore_errors=True)
