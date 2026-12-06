"""Book-related data objects."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    """A catalogue entry (one title, regardless of how many copies exist)."""

    serial_no: str
    title: str
    author: str
    book_type: str


@dataclass(frozen=True)
class BookSummary:
    """A book together with its copy counts, as shown in the catalogue."""

    serial_no: str
    title: str
    author: str
    book_type: str
    total_copies: int
    issued_copies: int
    available_copies: int

    def as_row(self):
        return (
            self.serial_no,
            self.title,
            self.author,
            self.book_type,
            self.total_copies,
            self.issued_copies,
            self.available_copies,
        )
