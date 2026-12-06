"""Physical copy data object."""
from dataclasses import dataclass

from config import ISSUABLE_CONDITIONS


@dataclass(frozen=True)
class Copy:
    """One physical copy of a book."""

    copy_id: int
    serial_no: str
    title: str
    condition: str
    issued: bool

    @property
    def status(self):
        return "Issued" if self.issued else "On shelf"

    @property
    def is_available(self):
        return (not self.issued) and self.condition in ISSUABLE_CONDITIONS

    def as_row(self):
        return (self.copy_id, self.serial_no, self.title, self.condition, self.status)
