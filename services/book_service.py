"""Business logic for the book catalogue."""
from typing import List, Optional

import config
from database import book_db
from database.db_connection import DuplicateRecordError
from models import Book, BookSummary
from services import validators as v
from services.exceptions import BusinessRuleError, NotFoundError


def _serial_sort_key(summary):
    """Numeric serials sort by value (2 before 10); text serials come after."""
    s = summary.serial_no
    if s.isdecimal():
        return (0, int(s), "", s)
    return (1, 0, s.lower(), s)


class BookService:
    def add_book(self, serial_no, title, author, book_type, copies, condition) -> Book:
        serial_no = v.validate_serial_no(serial_no)
        title = v.validate_title(title)
        author = v.validate_author(author)
        book_type = v.validate_book_type(book_type)
        copies = v.validate_copy_count(copies)
        condition = v.validate_condition(condition)

        if book_db.get_book(serial_no) is not None:
            raise BusinessRuleError(f"Serial no. '{serial_no}' already exists.")
        try:
            book_db.insert_book(serial_no, title, author, book_type, copies, condition)
        except DuplicateRecordError:
            raise BusinessRuleError(f"Serial no. '{serial_no}' already exists.") from None
        return Book(serial_no, title, author, book_type)

    def delete_book(self, serial_no) -> Book:
        serial_no = v.validate_serial_no(serial_no)
        book = book_db.get_book(serial_no)
        if book is None:
            raise NotFoundError(f"No book with serial no. '{serial_no}'.")
        issued = book_db.count_issued_copies(serial_no)
        if issued > 0:
            raise BusinessRuleError(
                f"Cannot delete '{serial_no}' while {issued} copy/copies are currently issued."
            )
        book_db.delete_book(serial_no)
        return book

    def search_books(self, text="", sort_by=config.DEFAULT_SORT) -> List[BookSummary]:
        sort_key = config.SORT_OPTIONS.get(sort_by, config.SORT_OPTIONS[config.DEFAULT_SORT])
        rows = book_db.search_books((text or "").strip(), sort_key)
        if sort_key.startswith("serial_"):
            rows = sorted(rows, key=_serial_sort_key, reverse=sort_key.endswith("desc"))
        return rows

    def get_availability(self, serial_no) -> Optional[BookSummary]:
        """Look up a book and its copy counts; None if it does not exist."""
        serial_no = (serial_no or "").strip()
        if not serial_no:
            return None
        return book_db.get_book_summary(serial_no)
