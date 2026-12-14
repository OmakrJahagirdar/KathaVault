"""Input validation helpers for KathaVault."""

import re
import sys

import config
from exceptions import ValidationError

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_INT_RE = re.compile(r"^[+-]?\d+$")


def clean_text(raw, label: str, max_length: int) -> str:
    """Trim text and verify it is non-empty, bounded, and free of control chars."""
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise ValidationError(f"{label} is required.")
    if len(text) > max_length:
        raise ValidationError(f"{label} must be {max_length} characters or fewer.")
    if _CONTROL_CHAR_RE.search(text):
        raise ValidationError(f"{label} contains characters that are not allowed.")
    return text


def validate_serial(raw) -> str:
    """Validate a book serial number."""
    return clean_text(raw, "Serial no.", config.MAX_SERIAL_LENGTH)


def validate_title(raw) -> str:
    """Validate a book title."""
    return clean_text(raw, "Title", config.MAX_TITLE_LENGTH)


def validate_author(raw) -> str:
    """Validate a book author."""
    return clean_text(raw, "Author", config.MAX_AUTHOR_LENGTH)


def validate_borrower(raw) -> str:
    """Validate a borrower name."""
    return clean_text(raw, "Borrower name", config.MAX_BORROWER_LENGTH)


def validate_book_type(raw) -> str:
    """Validate a book category, defaulting when blank."""
    text = "" if raw is None else str(raw).strip()
    if not text:
        return config.DEFAULT_BOOK_TYPE
    if text not in config.BOOK_TYPES:
        raise ValidationError(f"Type must be one of: {', '.join(config.BOOK_TYPES)}.")
    return text


def validate_condition(raw) -> str:
    """Validate physical copy condition."""
    text = "" if raw is None else str(raw).strip()
    if text not in config.CONDITIONS:
        raise ValidationError(f"Condition must be one of: {', '.join(config.CONDITIONS)}.")
    return text


def validate_int(raw, label: str, min_val: int, max_val: int) -> int:
    """Parse and range-check an integer input."""
    message = f"{label} must be a whole number between {min_val} and {max_val}."
    text = "" if raw is None else str(raw).strip()
    if not _INT_RE.match(text):
        raise ValidationError(message)
    value = int(text, 10)
    if value < min_val or value > max_val:
        raise ValidationError(message)
    return value


def validate_copy_count(raw, label: str = "No. of copies") -> int:
    """Validate a copy count for bulk creation."""
    return validate_int(raw, label, 1, config.MAX_COPIES_PER_ACTION)


def validate_loan_days(raw) -> int:
    """Validate loan duration in days."""
    return validate_int(raw, "Days", config.MIN_LOAN_DAYS, config.MAX_LOAN_DAYS)


def validate_record_id(raw, label: str = "ID") -> int:
    """Validate a positive integer database ID."""
    return validate_int(raw, label, 1, sys.maxsize)


def validate_theme(raw) -> str:
    """Validate UI theme name."""
    text = "" if raw is None else str(raw).strip()
    if text not in config.THEME_NAMES:
        raise ValidationError(f"Theme must be one of: {', '.join(config.THEME_NAMES)}.")
    return text
