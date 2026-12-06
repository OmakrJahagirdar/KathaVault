"""Business logic for physical copies."""
from typing import List

from database import book_db
from models import Copy
from services import validators as v
from services.exceptions import NotFoundError


class CopyService:
    def list_copies(self) -> List[Copy]:
        return book_db.list_copies()

    def update_condition(self, copy_id, condition) -> None:
        copy_id = v.validate_record_id(copy_id, "Copy ID")
        condition = v.validate_condition(condition)
        if not book_db.set_condition(copy_id, condition):
            raise NotFoundError(f"No copy with ID {copy_id}.")

    def add_copies(self, serial_no, count, condition) -> int:
        serial_no = v.validate_serial_no(serial_no)
        count = v.validate_copy_count(count, "No. of copies")
        condition = v.validate_condition(condition)
        if book_db.get_book(serial_no) is None:
            raise NotFoundError(f"No book with serial no. '{serial_no}'.")
        book_db.add_copies(serial_no, count, condition)
        return count
