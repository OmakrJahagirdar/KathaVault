"""End-to-end GUI test that drives the real widgets.

Skipped automatically when no display is available (e.g. a CI box without X).
Dialogs are replaced with recorders so the test never blocks.
"""
import unittest
from unittest import mock

try:
    import tkinter as tk
except ImportError:          # pragma: no cover
    tk = None

from services.container import Services
from tests.base import DatabaseTestCase


def _display_available():
    if tk is None:
        return False
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


@unittest.skipUnless(_display_available(), "no display / tkinter available")
class GuiSmokeTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        from gui.main_window import MainWindow
        self.app = MainWindow(Services.create(today_fn=self.today))
        self.app.update()
        self.books = self.app.pages["books"]
        self.issue = self.app.pages["issue"]
        self.copies = self.app.pages["copies"]
        self.dash = self.app.pages["dashboard"]

    def tearDown(self):
        self.app.destroy()
        super().tearDown()

    def add_book(self, serial="1", title="Dune", copies="2"):
        self.books.v_serial.set(serial)
        self.books.v_title.set(title)
        self.books.v_author.set("Herbert")
        self.books.v_copies.set(copies)
        self.books.on_add_book()

    def select(self, table, first_col_value):
        for iid in table.tree.get_children():
            if str(table.tree.item(iid, "values")[0]) == str(first_col_value):
                table.tree.selection_set(iid)
                return
        self.fail(f"row {first_col_value!r} not found")

    def test_pages_and_navigation(self):
        for key in self.app.pages:
            self.app.show_page(key)
            self.app.update()
        self.assertEqual(self.app.current_key, "copies")

    def test_add_issue_return_delete_flow(self):
        self.add_book()
        self.assertEqual(self.books.table.total_count, 1)
        self.assertEqual(self.books.v_title.get(), "")           # form cleared after success
        self.assertEqual(self.dash.cards["Copies"]._value.cget("text"), "2")

        self.issue.v_serial.set("1")
        self.issue.v_name.set("Asha")
        self.issue.on_issue()
        self.assertEqual(self.issue.table.total_count, 1)
        self.assertEqual(self.dash.cards["Issued"]._value.cget("text"), "1")
        self.assertEqual(self.dash.cards["Available"]._value.cget("text"), "1")

        self.select(self.issue.table, 1)
        self.issue.v_return_cond.set("Fair")
        self.issue.on_return()
        self.assertEqual(self.issue.table.total_count, 0)
        self.assertIn("Fair", [r[3] for r in (c.as_row() for c in self.app.services.copies.list_copies())])

        with mock.patch("gui.books_page.messagebox.askyesno", return_value=True):
            self.select(self.books.table, "1")
            self.books.on_delete_book()
        self.assertEqual(self.books.table.total_count, 0)

    def test_validation_errors_are_reported_not_raised(self):
        with mock.patch("gui.base_page.messagebox.showwarning") as warn:
            self.books.v_serial.set("1")             # title/author missing
            self.books.on_add_book()
            warn.assert_called_once()
        self.assertEqual(self.books.table.total_count, 0)

        with mock.patch("gui.base_page.messagebox.showerror") as err:
            self.add_book("9", "Real")
            self.add_book("9", "Duplicate")          # same serial
            err.assert_called_once()

    def test_search_and_heading_sort(self):
        self.add_book("1", "Banana")
        self.add_book("2", "Apple")
        self.books.v_search.set("app")
        self.app.update()
        self.assertEqual(self.books.table.visible_count, 1)
        self.books.v_search.set("")
        self.books.table._on_heading("Title")
        titles = [self.books.table.tree.item(i, "values")[1] for i in self.books.table.tree.get_children()]
        self.assertEqual(titles, ["Apple", "Banana"])

    def test_copy_condition_update_and_add_copies(self):
        self.add_book()
        self.select(self.copies.table, 1)
        self.copies.v_cond.set("Damaged")
        self.copies.on_set_condition()
        self.assertEqual(self.app.services.copies.list_copies()[0].condition, "Damaged")
        self.select(self.copies.table, 1)
        self.copies.v_add_count.set("2")
        self.copies.on_add_copies()
        self.assertEqual(self.copies.table.total_count, 4)

    def test_theme_toggle_is_saved(self):
        start = self.app.theme.name
        self.app.toggle_theme()
        self.assertNotEqual(self.app.theme.name, start)
        self.assertEqual(Services.create().settings.get_theme(), self.app.theme.name)
        self.app.update()


if __name__ == "__main__":
    unittest.main()
