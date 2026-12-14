# KathaVault

A lightweight library management system for tracking books, physical copies, their condition, and loans. It has a browser-based UI backed by a small Python server and a SQLite database, with no third-party dependencies.

**Version:** 2.0.0

## Languages & Technologies

| Language | Used for |
|----------|----------|
| **Python** (3.10+) | Backend: HTTP server, REST API, business logic, validation |
| **JavaScript** (vanilla) | Frontend: UI logic and the API client layer |
| **HTML5** | Page structure for each screen |
| **CSS3** | Styling, dark/light themes, responsive layout |
| **SQL** (SQLite) | Database schema and queries |

Only the Python standard library is used (`http.server`, `sqlite3`, `csv`, `argparse`, etc.), so there is nothing to install.

## Features

- **Dashboard**: live stats (books, copies, issued, available, overdue), overdue list, and loans due in the next 7 days
- **Books**: add titles with multiple copies, search, sort, and delete
- **Issue / Return**: lend a book to a borrower for 1-90 days, with an availability check and a condition update on return
- **Copies & Condition**: view every physical copy, update its condition (Good, Fair, Damaged, Lost), and add more copies
- **Loan History**: search and filter all loans (active or returned)
- **CSV Export**: export books and loan history (with protection against spreadsheet formula injection)
- **Dark / Light theme**: saved in the database and in the browser
- **Keyboard shortcuts**: `Ctrl+1` to `Ctrl+5` to switch between pages

## Business Rules

- Only copies in **Good** or **Fair** condition can be lent. **Good** copies are issued before **Fair** ones.
- A book cannot be deleted while any of its copies are on loan.
- Serial numbers must be unique.
- Loan length is 1-90 days (default 14), and up to 500 copies can be added per action.

## Project Structure

```
KathaVault/
├── kathavault.db        # SQLite database (created automatically on first run)
├── css/
│   └── style.css        # Styles and theme variables
├── html/
│   ├── index.html       # Dashboard
│   ├── books.html       # Books catalogue
│   ├── issue.html       # Issue / Return
│   ├── copies.html      # Copies & Condition
│   └── history.html     # Loan history
├── js/
│   ├── db.js            # Data layer: HTTP client for the REST API
│   └── app.js           # UI logic and page behaviour
└── python/
    ├── server.py        # HTTP server + REST API routes
    ├── services.py      # Business logic and SQL queries
    ├── database.py      # SQLite connection and schema setup
    ├── validators.py    # Input validation
    ├── helpers.py       # Date, sorting, and CSV helpers
    ├── exceptions.py    # Domain exceptions mapped to HTTP status codes
    └── config.py        # Constants and configuration
```

## Getting Started

### Requirements

- Python 3.10 or newer
- Any modern web browser

### Run

From the project root:

```bash
python python/server.py
```

Then open **http://127.0.0.1:8000/** in your browser.

Optional arguments:

```bash
python python/server.py --host 127.0.0.1 --port 8000
```

The database file `kathavault.db` and its tables are created automatically on first launch.

## REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/stats` | Dashboard statistics |
| GET | `/api/books?q=&sort=` | Search and sort books |
| POST | `/api/books` | Add a book with copies |
| DELETE | `/api/books?serial_no=` | Delete a book |
| GET | `/api/books/availability?serial_no=` | Availability for a book |
| GET | `/api/copies` | List all copies |
| POST | `/api/copies` | Add copies to a book |
| PATCH | `/api/copies/{id}/condition` | Update a copy's condition |
| GET | `/api/issues` | Active loans |
| POST | `/api/issues` | Issue a book |
| POST | `/api/issues/return` | Return a book |
| GET | `/api/issues/overdue` | Overdue loans |
| GET | `/api/issues/due-soon?days=` | Loans due soon |
| GET | `/api/issues/history?q=&status=` | Loan history |
| GET / PUT | `/api/theme` | Get or set the theme |
| GET | `/api/export/books.csv` | Export books |
| GET | `/api/export/history.csv` | Export loan history |
| GET | `/api/health` | Health check |

Errors return JSON in the form `{"error": "...", "type": "ValidationError"}` with status 400 (validation), 404 (not found), or 409 (business rule violation).

## Database Schema

- **books**: `serial_no` (PK), `title`, `author`, `book_type`
- **copies**: `copy_id` (PK), `serial_no` (FK), `condition`, `issued`
- **issues**: `issue_id` (PK), `copy_id` (FK), `borrower`, `issue_date`, `days`, `due_date`, `return_date`
- **settings**: `key` (PK), `value`

## License

Add your preferred license here.
