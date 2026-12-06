"""Pure input-validation helpers.  Each returns the cleaned value or raises
:class:`ValidationError` with a message that can be shown to the user."""
import config
from services.exceptions import ValidationError


def _clean_text(raw, label, max_length):
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise ValidationError(f"{label} is required.")
    if len(text) > max_length:
        raise ValidationError(f"{label} must be {max_length} characters or fewer.")
    if not text.isprintable():
        raise ValidationError(f"{label} contains characters that are not allowed.")
    return text


def validate_serial_no(raw):
    return _clean_text(raw, "Serial no.", config.MAX_SERIAL_LENGTH)


def validate_title(raw):
    return _clean_text(raw, "Title", config.MAX_TITLE_LENGTH)


def validate_author(raw):
    return _clean_text(raw, "Author", config.MAX_AUTHOR_LENGTH)


def validate_borrower(raw):
    return _clean_text(raw, "Borrower name", config.MAX_BORROWER_LENGTH)


def validate_book_type(raw):
    text = "" if raw is None else str(raw).strip()
    if not text:
        return config.DEFAULT_BOOK_TYPE
    if text not in config.BOOK_TYPES:
        raise ValidationError(f"Type must be one of: {', '.join(config.BOOK_TYPES)}.")
    return text


def validate_condition(raw):
    text = "" if raw is None else str(raw).strip()
    if text not in config.CONDITIONS:
        raise ValidationError(f"Condition must be one of: {', '.join(config.CONDITIONS)}.")
    return text


def validate_int(raw, label, minimum, maximum):
    """Parse a whole number within ``[minimum, maximum]``."""
    message = f"{label} must be a whole number between {minimum} and {maximum}."
    if isinstance(raw, bool):
        raise ValidationError(message)
    try:
        value = raw if isinstance(raw, int) else int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValidationError(message) from None
    if not minimum <= value <= maximum:
        raise ValidationError(message)
    return value


def validate_copy_count(raw, label="No. of copies"):
    return validate_int(raw, label, 1, config.MAX_COPIES_PER_ACTION)


def validate_loan_days(raw):
    return validate_int(raw, "Days", config.MIN_LOAN_DAYS, config.MAX_LOAN_DAYS)


def validate_record_id(raw, label="ID"):
    return validate_int(raw, label, 1, 2 ** 62)
