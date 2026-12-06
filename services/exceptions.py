"""Exception hierarchy used across the service and GUI layers.

The GUI only needs to import from this module to handle every failure the
lower layers can report.
"""
from database.db_connection import DatabaseError  # re-exported for the GUI


class LibraryError(Exception):
    """Base class for expected, user-facing problems."""


class ValidationError(LibraryError):
    """The supplied input is missing or malformed."""


class NotFoundError(LibraryError):
    """The requested book, copy or issue does not exist."""


class BusinessRuleError(LibraryError):
    """The action is well-formed but not allowed (e.g. no copy available)."""


__all__ = [
    "LibraryError",
    "ValidationError",
    "NotFoundError",
    "BusinessRuleError",
    "DatabaseError",
]
