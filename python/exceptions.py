"""Domain exception hierarchy for KathaVault."""


class LibraryError(Exception):
    """Base error for all library operations."""

    status_code = 500


class ValidationError(LibraryError):
    """Raised when user input fails validation."""

    status_code = 400


class NotFoundError(LibraryError):
    """Raised when a requested book, copy, or issue does not exist."""

    status_code = 404


class BusinessRuleError(LibraryError):
    """Raised when an operation violates library lending or inventory rules."""

    status_code = 409
