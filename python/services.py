"""Business logic and SQLite queries for KathaVault."""

import config
from database import get_connection
from exceptions import BusinessRuleError, NotFoundError
import helpers
import validators


_BOOK_SUMMARY_SQL = """
SELECT
    b.serial_no,
    b.title,
    b.author,
    b.book_type,
    COUNT(c.copy_id) AS total_copies,
    COALESCE(SUM(CASE WHEN c.issued = 1 THEN 1 ELSE 0 END), 0) AS issued_copies,
    COALESCE(SUM(CASE WHEN c.issued = 0 AND c.condition IN ('Good', 'Fair') THEN 1 ELSE 0 END), 0) AS available_copies
FROM books b
LEFT JOIN copies c ON c.serial_no = b.serial_no
"""


def _row_to_book_summary(row) -> dict:
    return {
        "serial_no": row["serial_no"],
        "title": row["title"],
        "author": row["author"],
        "book_type": row["book_type"],
        "total_copies": int(row["total_copies"]),
        "issued_copies": int(row["issued_copies"]),
        "available_copies": int(row["available_copies"]),
    }


def _fetch_all_issue_rows(conn) -> list[dict]:
    now = helpers.today()
    rows = conn.execute(
        """
        SELECT
            i.issue_id,
            i.copy_id,
            c.serial_no,
            b.title,
            i.borrower,
            i.issue_date,
            i.days,
            i.due_date,
            i.return_date
        FROM issues i
        JOIN copies c ON c.copy_id = i.copy_id
        JOIN books b ON b.serial_no = c.serial_no
        """
    ).fetchall()
    return [helpers.issue_payload(dict(r), now) for r in rows]


# --------------------------------------------------------------------- Books
def add_book(serial_no, title, author, book_type, copies, condition) -> dict:
    serial_no = validators.validate_serial(serial_no)
    title = validators.validate_title(title)
    author = validators.validate_author(author)
    book_type = validators.validate_book_type(book_type)
    copies = validators.validate_copy_count(copies)
    condition = validators.validate_condition(condition)

    with get_connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM books WHERE serial_no = ?", (serial_no,)
        ).fetchone()
        if exists:
            raise BusinessRuleError(f"Serial no. '{serial_no}' already exists.")

        conn.execute(
            "INSERT INTO books (serial_no, title, author, book_type) VALUES (?, ?, ?, ?)",
            (serial_no, title, author, book_type),
        )
        conn.executemany(
            "INSERT INTO copies (serial_no, condition, issued) VALUES (?, ?, 0)",
            [(serial_no, condition)] * copies,
        )

    return {
        "serial_no": serial_no,
        "title": title,
        "author": author,
        "book_type": book_type,
    }


def delete_book(serial_no) -> dict:
    serial_no = validators.validate_serial(serial_no)

    with get_connection() as conn:
        book = conn.execute(
            "SELECT serial_no, title, author, book_type FROM books WHERE serial_no = ?",
            (serial_no,),
        ).fetchone()
        if not book:
            raise NotFoundError(f"No book with serial no. '{serial_no}'.")

        issued_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM copies WHERE serial_no = ? AND issued = 1",
            (serial_no,),
        ).fetchone()["cnt"]
        if issued_count > 0:
            raise BusinessRuleError(
                f"Cannot delete '{serial_no}' while {issued_count} copy/copies are currently issued."
            )

        conn.execute("DELETE FROM books WHERE serial_no = ?", (serial_no,))
        return dict(book)


def search_books(text: str = "", sort_by: str = config.DEFAULT_SORT) -> list[dict]:
    sort_key = config.SORT_OPTIONS.get(
        sort_by, config.SORT_OPTIONS[config.DEFAULT_SORT]
    )
    needle = (text or "").strip().lower()

    with get_connection() as conn:
        if needle:
            like = f"%{needle}%"
            rows = conn.execute(
                _BOOK_SUMMARY_SQL
                + """
                WHERE LOWER(b.serial_no) LIKE ?
                   OR LOWER(b.title) LIKE ?
                   OR LOWER(b.author) LIKE ?
                   OR LOWER(b.book_type) LIKE ?
                GROUP BY b.serial_no, b.title, b.author, b.book_type
                """,
                (like, like, like, like),
            ).fetchall()
        else:
            rows = conn.execute(
                _BOOK_SUMMARY_SQL + " GROUP BY b.serial_no, b.title, b.author, b.book_type"
            ).fetchall()

    items = [_row_to_book_summary(r) for r in rows]

    if sort_key == "title_asc":
        items.sort(key=lambda b: (b["title"].lower(), helpers.serial_sort_key(b["serial_no"])))
    elif sort_key == "title_desc":
        items.sort(key=lambda b: helpers.serial_sort_key(b["serial_no"]))
        items.sort(key=lambda b: b["title"].lower(), reverse=True)
    elif sort_key == "serial_asc":
        items.sort(key=lambda b: helpers.serial_sort_key(b["serial_no"]))
    else:
        items.sort(key=lambda b: helpers.serial_sort_key(b["serial_no"]), reverse=True)

    return items


def get_availability(serial_no: str | None) -> dict | None:
    serial = (serial_no or "").strip()
    if not serial:
        return None
    with get_connection() as conn:
        row = conn.execute(
            _BOOK_SUMMARY_SQL + " WHERE b.serial_no = ? GROUP BY b.serial_no, b.title, b.author, b.book_type",
            (serial,),
        ).fetchone()
    return _row_to_book_summary(row) if row else None


# -------------------------------------------------------------------- Copies
def list_copies() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.copy_id, c.serial_no, COALESCE(b.title, '') AS title, c.condition, c.issued
            FROM copies c
            LEFT JOIN books b ON b.serial_no = c.serial_no
            ORDER BY LOWER(COALESCE(b.title, '')), c.copy_id ASC
            """
        ).fetchall()
    return [
        {
            "copy_id": int(r["copy_id"]),
            "serial_no": r["serial_no"],
            "title": r["title"],
            "condition": r["condition"],
            "issued": bool(r["issued"]),
        }
        for r in rows
    ]


def update_condition(copy_id, condition) -> None:
    copy_id = validators.validate_record_id(copy_id, "Copy ID")
    condition = validators.validate_condition(condition)

    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE copies SET condition = ? WHERE copy_id = ?",
            (condition, copy_id),
        )
        if cur.rowcount == 0:
            raise NotFoundError(f"No copy with ID {copy_id}.")


def add_copies(serial_no, count, condition) -> int:
    serial_no = validators.validate_serial(serial_no)
    count = validators.validate_copy_count(count, "No. of copies")
    condition = validators.validate_condition(condition)

    with get_connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM books WHERE serial_no = ?", (serial_no,)
        ).fetchone()
        if not exists:
            raise NotFoundError(f"No book with serial no. '{serial_no}'.")

        conn.executemany(
            "INSERT INTO copies (serial_no, condition, issued) VALUES (?, ?, 0)",
            [(serial_no, condition)] * count,
        )
    return count


# -------------------------------------------------------------------- Issues
def compute_due_date(days) -> str:
    return helpers.add_days(helpers.today(), validators.validate_loan_days(days))


def issue_book(serial_no, borrower, days) -> dict:
    serial_no = validators.validate_serial(serial_no)
    borrower = validators.validate_borrower(borrower)
    days = validators.validate_loan_days(days)

    with get_connection() as conn:
        book = conn.execute(
            "SELECT 1 FROM books WHERE serial_no = ?", (serial_no,)
        ).fetchone()
        if not book:
            raise NotFoundError("No book with that serial no.")

        # Copies in "Good" condition are handed out before "Fair" ones.
        copy = conn.execute(
            """
            SELECT copy_id
            FROM copies
            WHERE serial_no = ? AND issued = 0 AND condition IN ('Good', 'Fair')
            ORDER BY CASE WHEN condition = 'Good' THEN 0 ELSE 1 END, copy_id ASC
            LIMIT 1
            """,
            (serial_no,),
        ).fetchone()
        if not copy:
            raise BusinessRuleError("No copy of this book is available right now.")

        copy_id = int(copy["copy_id"])
        issue_date = helpers.today()
        due_date = helpers.add_days(issue_date, days)

        issue_id = conn.insert_returning_id(
            """
            INSERT INTO issues (copy_id, borrower, issue_date, days, due_date, return_date)
            VALUES (?, ?, ?, ?, ?, NULL)
            """,
            (copy_id, borrower, issue_date, days, due_date),
            "issue_id",
        )
        conn.execute("UPDATE copies SET issued = 1 WHERE copy_id = ?", (copy_id,))

    return {
        "issue_id": issue_id,
        "copy_id": copy_id,
        "serial_no": serial_no,
        "borrower": borrower,
        "due_date": due_date,
    }


def return_book(issue_id, condition) -> None:
    issue_id = validators.validate_record_id(issue_id, "Issue ID")
    condition = validators.validate_condition(condition)

    with get_connection() as conn:
        issue = conn.execute(
            "SELECT issue_id, copy_id, return_date FROM issues WHERE issue_id = ?",
            (issue_id,),
        ).fetchone()
        if not issue:
            raise NotFoundError(f"No issue with ID {issue_id}.")
        if issue["return_date"]:
            raise BusinessRuleError("This issue is already returned.")

        conn.execute(
            "UPDATE issues SET return_date = ? WHERE issue_id = ?",
            (helpers.today(), issue_id),
        )
        conn.execute(
            "UPDATE copies SET issued = 0, condition = ? WHERE copy_id = ?",
            (condition, issue["copy_id"]),
        )


def list_active_issues() -> list[dict]:
    with get_connection() as conn:
        all_rows = _fetch_all_issue_rows(conn)
    active = [row for row in all_rows if not row["return_date"]]
    active.sort(key=lambda i: (i["due_date"], i["issue_id"]))
    return active


def list_overdue() -> list[dict]:
    return [i for i in list_active_issues() if i["days_overdue"] > 0]


def list_due_soon(within_days: int = config.DUE_SOON_DAYS) -> list[dict]:
    return [
        i
        for i in list_active_issues()
        if 0 <= i["days_remaining"] <= within_days
    ]


def list_history(text: str = "", status: str = "all") -> list[dict]:
    if status not in ("all", "active", "returned"):
        status = "all"
    needle = (text or "").strip()[:100].lower()

    with get_connection() as conn:
        rows = _fetch_all_issue_rows(conn)

    filtered = []
    for item in rows:
        if status == "active" and item["return_date"]:
            continue
        if status == "returned" and not item["return_date"]:
            continue
        if needle and not any(
            needle in str(item[field]).lower()
            for field in ("borrower", "title", "serial_no")
        ):
            continue
        if item["return_date"]:
            item = {**item, "days_overdue": 0, "status_text": "Returned"}
        filtered.append(item)

    filtered.sort(key=lambda i: i["issue_id"], reverse=True)
    return filtered[:1000]


# ----------------------------------------------------------------- Dashboard
def get_stats() -> dict:
    now = helpers.today()
    with get_connection() as conn:
        total_books = conn.execute("SELECT COUNT(*) AS cnt FROM books").fetchone()["cnt"]
        total_copies = conn.execute("SELECT COUNT(*) AS cnt FROM copies").fetchone()["cnt"]
        issued_copies = conn.execute(
            "SELECT COUNT(*) AS cnt FROM copies WHERE issued = 1"
        ).fetchone()["cnt"]
        available_copies = conn.execute(
            "SELECT COUNT(*) AS cnt FROM copies WHERE issued = 0 AND condition IN ('Good', 'Fair')"
        ).fetchone()["cnt"]
        overdue_issues = conn.execute(
            "SELECT COUNT(*) AS cnt FROM issues WHERE return_date IS NULL AND due_date < ?",
            (now,),
        ).fetchone()["cnt"]

    return {
        "total_books": int(total_books),
        "total_copies": int(total_copies),
        "issued_copies": int(issued_copies),
        "available_copies": int(available_copies),
        "overdue_issues": int(overdue_issues),
    }


# --------------------------------------------------------------------- Theme
def get_theme() -> str:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'theme'"
        ).fetchone()
    if row and row["value"] in config.THEME_NAMES:
        return row["value"]
    return config.DEFAULT_THEME


def set_theme(name: str) -> str:
    name = validators.validate_theme(name)
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO settings (key, value) VALUES ('theme', ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (name,),
        )
    return name


# ---------------------------------------------------------------- CSV export
def books_csv() -> str:
    rows = [
        [
            b["serial_no"],
            b["title"],
            b["author"],
            b["book_type"],
            b["total_copies"],
            b["issued_copies"],
            b["available_copies"],
        ]
        for b in search_books("", "Serial No. (Asc)")
    ]
    return helpers.to_csv(
        ["Serial", "Title", "Author", "Type", "Copies", "Issued", "Available"],
        rows,
    )


def history_csv() -> str:
    rows = [
        [
            i["issue_id"],
            i["serial_no"],
            i["title"],
            i["borrower"],
            i["issue_date"],
            i["due_date"],
            i["return_date"] or "",
        ]
        for i in reversed(list_history())
    ]
    return helpers.to_csv(
        ["Loan", "Serial", "Title", "Borrower", "Issued", "Due", "Returned"],
        rows,
    )
