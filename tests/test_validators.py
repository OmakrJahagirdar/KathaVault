import unittest

from services import validators as v
from services.exceptions import ValidationError


class ValidatorTests(unittest.TestCase):
    def test_text_is_stripped(self):
        self.assertEqual(v.validate_title("  Dune  "), "Dune")

    def test_required_text(self):
        for func in (v.validate_serial_no, v.validate_title, v.validate_author, v.validate_borrower):
            with self.assertRaises(ValidationError):
                func("   ")
            with self.assertRaises(ValidationError):
                func(None)

    def test_text_too_long(self):
        with self.assertRaises(ValidationError):
            v.validate_serial_no("x" * 51)

    def test_control_characters_rejected(self):
        with self.assertRaises(ValidationError):
            v.validate_title("bad\x00title")
        with self.assertRaises(ValidationError):
            v.validate_title("two\nlines")

    def test_book_type_defaults_and_checks(self):
        self.assertEqual(v.validate_book_type(""), "Other")
        self.assertEqual(v.validate_book_type("Poetry"), "Poetry")
        with self.assertRaises(ValidationError):
            v.validate_book_type("Cookbooks")

    def test_condition(self):
        self.assertEqual(v.validate_condition("Fair"), "Fair")
        with self.assertRaises(ValidationError):
            v.validate_condition("Mint")

    def test_integers(self):
        self.assertEqual(v.validate_copy_count("3"), 3)
        self.assertEqual(v.validate_copy_count(" 7 "), 7)
        for bad in ("0", "-1", "abc", "1.5", "", None, True, "501"):
            with self.assertRaises(ValidationError, msg=repr(bad)):
                v.validate_copy_count(bad)

    def test_loan_days_bounds(self):
        self.assertEqual(v.validate_loan_days("1"), 1)
        self.assertEqual(v.validate_loan_days(90), 90)
        for bad in ("0", "91", "x"):
            with self.assertRaises(ValidationError):
                v.validate_loan_days(bad)


if __name__ == "__main__":
    unittest.main()
