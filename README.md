# KathaVault

A desktop and web application for running a small library: keep a catalogue of books, track every
physical copy and its condition, lend books out, take them back, and see at a glance what is
overdue. Runs locally as a **Tkinter + SQLite** desktop app (zero third-party dependencies) or as a
**FastAPI + PostgreSQL** web app ready to deploy free on **Render + Neon**.

This is a modular refactor of the original single-file `Library.py`. Every original feature is
preserved, and your existing `library.db` keeps working (see [Migrating](#migrating-your-existing-data)).

## Features

| Area | What you can do |
|---|---|
| **Dashboard** | Cards for **Books, Copies, Issued, Available, Overdue**; lists of overdue loans and loans due in the next 7 days |
| **Books** | Add a book with any number of copies, delete a book (blocked while a copy is out), search by serial / title / author / type, sort by title or serial number (serials sort numerically: 2 before 10), click any column heading to sort |
| **Issue / Return** | Issue a book to a borrower for 1-90 days (due date calculated automatically, with a live availability + due-date preview), see all active loans, return a book and record its condition on return. **Overdue loans are highlighted** with how many days late |
| **Copies & Condition** | See every physical copy, change its condition (Good / Fair / Damaged / Lost), add more copies of an existing book |
| **Themes** | Dark and light themes, switched from the sidebar and **remembered between runs** |

Only copies in *Good* or *Fair* condition that are not already on loan can be issued.

## Quick start

### Desktop app (Tkinter + SQLite)

```bash
python main.py
```

Requires **Python 3.8+**. Tkinter ships with Python on Windows and macOS. On Debian/Ubuntu:
`sudo apt install python3-tk`.

The database file `library.db` is created automatically next to `main.py` on first launch.
Keyboard: **Ctrl+1 ... Ctrl+4** switch pages, **Enter** submits the Add / Issue forms.

### Web app (FastAPI + SQLite / PostgreSQL)

```bash
pip install -r requirements.txt
uvicorn web.app:app --reload
```

Open `http://127.0.0.1:8000`. By default it uses `library.db`; set `DATABASE_URL` (or `POSTGRES_URL`)
to a PostgreSQL connection string to use PostgreSQL instead.

### Deploying free on Render + Neon

1. Create a free PostgreSQL database at neon.com and copy its connection string.
2. Push this repository to GitHub.
3. On render.com choose **New > Blueprint** and select the repository (it reads [render.yaml](render.yaml)).
4. Enter `DATABASE_URL` (the Neon string) and `LIBRARY_ADMIN_PASSWORD` (your librarian password).
5. Deploy. Tables are created automatically on the first request. Check `/api/health` shows `"backend":"postgresql"`.

Free Render services sleep after about 15 minutes idle (the next visit takes about a minute); your data stays in Neon.

## Project structure

```
Library/
├── main.py                 Entry point: logging, DB initialisation, launches the desktop window
├── config.py               Paths, PostgreSQL URL detection, constants and limits
├── render.yaml             Render blueprint (free web service)
├── requirements.txt        FastAPI, Uvicorn and psycopg[binary] (for web / Render mode)
├── README.md
├── web/
│   ├── app.py              FastAPI REST API + exception mapping
│   └── index.html          Responsive dark/light single-page web UI
├── database/               ALL SQL lives here - supports SQLite and PostgreSQL
│   ├── db_connection.py    Connection wrapper: ?/%s adaptation, foreign keys, commit/rollback, errors
│   ├── db_setup.py         Creates tables and indexes automatically for SQLite or PostgreSQL
│   ├── book_db.py          Books *and their copies*: CRUD, search, copy counts, dashboard snapshot
│   ├── issue_db.py         Issuing, returning, active loans, overdue count
│   └── settings_db.py      Key/value settings (saved theme)
├── models/                 Plain dataclasses passed between layers (Book, BookSummary, Copy, Issue, ...)
├── services/               Business logic + validation. No SQL, no Tkinter
│   ├── validators.py       Input cleaning/validation helpers
│   ├── exceptions.py       LibraryError > ValidationError / NotFoundError / BusinessRuleError
│   ├── book_service.py     Add/delete/search/sort books
│   ├── issue_service.py    Due-date calculation, issue, return, overdue / due-soon logic
│   ├── copy_service.py     Condition updates, adding copies
│   ├── stats_service.py    Dashboard figures
│   ├── settings_service.py Theme preference
│   └── container.py        Builds all services once and hands them to the GUI
├── gui/                    Tkinter only - never touches SQL
│   ├── main_window.py      Sidebar navigation, header, status bar, theme toggle
│   ├── dashboard.py        Stat cards + overdue / due-soon tables
│   ├── books_page.py       Add form, catalogue table, search/sort/delete
│   ├── issue_return_page.py  Issue form, active-loans table, return bar
│   ├── copies_page.py      Copies table, condition update, add copies
│   ├── themes.py           Dark/light palettes and the ttk styling engine
│   ├── widgets.py          Reusable Card, StatCard, DataTable
│   └── base_page.py        AppContext + shared error-handling for pages
└── tests/                  unittest suite (see below)
```

### How the layers fit together

```
  gui/  ──►  services/  ──►  database/  ──►  library.db
  (widgets)   (rules,          (SQL only)
              validation)
            models/ are the plain objects passed between all three
```

* A page calls a service (`self.services.issues.issue_book(...)`) and shows the result.
* Services validate input, apply rules, and raise `LibraryError` subclasses with messages meant for
  humans.
* The database layer uses **parameterised queries only** (the one dynamic piece - `ORDER BY` - is
  chosen from a fixed whitelist, never built from user text) and raises `DatabaseError`.
* `BasePage.run()` turns every failure into a friendly dialog: validation problems as warnings,
  rule violations as errors, database trouble as "Database error", and anything unexpected is
  logged to `library.log` instead of crashing the app.

## Database

One SQLite file, `library.db`, with foreign keys enforced on every connection.

| Table | Purpose |
|---|---|
| `books` | `serial_no` (PK), `title`, `author`, `book_type` |
| `copies` | `copy_id` (PK), `serial_no` -> books, `condition` (checked), `issued` (0/1) |
| `issues` | `issue_id` (PK), `copy_id` -> copies, `borrower`, `issue_date`, `days`, `due_date`, `return_date` (NULL while out) |
| `settings` | `key` (PK), `value` - holds the theme |

Writes that span tables (adding a book + its copies, issuing, returning, deleting a book with its
history) each run in a single transaction, so a failure never leaves half-written data.
Set the environment variable `LIBRARY_DB=/path/to/file.db` to use a different database file.

## Migrating your existing data

The table and column names are identical to the original app. Copy your old `library.db` into the
`Library/` folder (next to `main.py`) and start the app - nothing else is required. The original
app created `library.db` in whichever folder you ran it from, so look there.

## Tests

```bash
python -m unittest discover -v        # run everything from the project root
```

| File | Covers |
|---|---|
| `test_validators.py` | Every validation rule and its error cases |
| `test_database.py` | Schema creation, foreign keys, duplicates + rollback, SQL-injection safety, search wildcards, issue/return transactions, compatibility with the original schema |
| `test_services.py` | Due dates, overdue/"due today" logic, issue/return rules, sorting, statistics, theme persistence |
| `test_gui_smoke.py` | Drives the real widgets: add -> issue -> return -> delete, validation dialogs, search, heading sort, theme saving. **Skipped automatically if no display is available** |

Tests use a throw-away database per test and a fixed "today", so they never touch your real data.
On a headless Linux box run the GUI tests with `xvfb-run python -m unittest discover`.

## Customising

* **Book types, conditions, loan limits, sort options** - edit `config.py`.
* **Colours** - edit the two palettes in `gui/themes.py`; every widget picks them up.
* **A new page** - subclass `gui.base_page.BasePage`, implement `refresh()`, and add one line to
  `PAGES` in `gui/main_window.py`.
* **Fonts** - the app picks the first installed family from Segoe UI, SF Pro, Helvetica Neue,
  Inter, Ubuntu, Cantarell, Noto Sans, DejaVu Sans, Arial.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | Linux: `sudo apt install python3-tk` (Fedora: `sudo dnf install python3-tkinter`) |
| "The database could not be opened" | The folder is read-only or the file is locked/corrupt. Check permissions, or point `LIBRARY_DB` at a writable path |
| Something unexpected happened | Details are in `library.log` next to `main.py` |
