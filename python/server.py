"""HTTP server and shared REST API handler for KathaVault (local & Vercel)."""

import argparse
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

_PYTHON_DIR = str(Path(__file__).resolve().parent)
if _PYTHON_DIR not in sys.path:
    sys.path.insert(0, _PYTHON_DIR)

import config
import database
from exceptions import LibraryError, ValidationError
import services

_ALLOWED_STATIC = {
    "/html/index.html",
    "/html/books.html",
    "/html/issue.html",
    "/html/copies.html",
    "/html/history.html",
    "/css/style.css",
    "/js/db.js",
    "/js/app.js",
}

_PAGE_REDIRECTS = {
    "/": "/html/index.html",
    "/index.html": "/html/index.html",
    "/books.html": "/html/books.html",
    "/issue.html": "/html/issue.html",
    "/copies.html": "/html/copies.html",
    "/history.html": "/html/history.html",
}


class KathaVaultAPIMixin:
    """Shared JSON/CSV REST API routing for local and Vercel handlers."""

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header(
            "Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        )
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):  # noqa: A002
        print(f"[{self.address_string()}] {format % args}")

    def _send_json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_csv(self, text: str, filename: str) -> None:
        body = ("\ufeff" + text).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("Request body must be valid JSON.") from exc
        if not isinstance(data, dict):
            raise ValidationError("Request body must be a JSON object.")
        return data

    def _handle_api(self, fn) -> None:
        try:
            fn()
        except LibraryError as exc:
            self._send_json(
                {"error": str(exc), "type": exc.__class__.__name__},
                status=exc.status_code,
            )
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._send_json(
                {"error": str(exc) or "Internal server error", "type": "LibraryError"},
                status=500,
            )

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self.end_headers()

    def handle_api_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query, keep_blank_values=True)
        param = lambda key, default="": qs.get(key, [default])[0]

        def route():
            if path == "/api/health":
                backend = "postgres" if config.get_database_url() else "sqlite"
                self._send_json({"ok": True, "database": backend})
            elif path == "/api/stats":
                self._send_json(services.get_stats())
            elif path == "/api/books":
                self._send_json(
                    services.search_books(
                        param("q", ""), param("sort", config.DEFAULT_SORT)
                    )
                )
            elif path == "/api/books/availability":
                self._send_json(
                    {"availability": services.get_availability(param("serial_no", ""))}
                )
            elif path == "/api/copies":
                self._send_json(services.list_copies())
            elif path == "/api/issues":
                self._send_json(services.list_active_issues())
            elif path == "/api/issues/overdue":
                self._send_json(services.list_overdue())
            elif path == "/api/issues/due-soon":
                days_raw = param("days", "")
                within = int(days_raw) if days_raw.isdigit() else config.DUE_SOON_DAYS
                self._send_json(services.list_due_soon(within))
            elif path == "/api/issues/history":
                self._send_json(
                    services.list_history(param("q", ""), param("status", "all"))
                )
            elif path == "/api/theme":
                self._send_json({"theme": services.get_theme()})
            elif path == "/api/export/books.csv":
                self._send_csv(services.books_csv(), "books.csv")
            elif path == "/api/export/history.csv":
                self._send_csv(services.history_csv(), "history.csv")
            else:
                self._send_json({"error": "Endpoint not found."}, status=404)

        self._handle_api(route)

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path

        def route():
            data = self._read_json_body()
            if path == "/api/books":
                book = services.add_book(
                    data.get("serial_no"),
                    data.get("title"),
                    data.get("author"),
                    data.get("book_type"),
                    data.get("copies"),
                    data.get("condition"),
                )
                self._send_json(book, status=201)
            elif path == "/api/copies":
                added = services.add_copies(
                    data.get("serial_no"),
                    data.get("count"),
                    data.get("condition"),
                )
                self._send_json({"added": added}, status=201)
            elif path == "/api/issues":
                receipt = services.issue_book(
                    data.get("serial_no"),
                    data.get("borrower"),
                    data.get("days"),
                )
                self._send_json(receipt, status=201)
            elif path == "/api/issues/return":
                services.return_book(data.get("issue_id"), data.get("condition"))
                self._send_json({"ok": True})
            else:
                self._send_json({"error": "Endpoint not found."}, status=404)

        self._handle_api(route)

    def do_PATCH(self):  # noqa: N802
        path = urlparse(self.path).path

        def route():
            data = self._read_json_body()
            if path.startswith("/api/copies/") and path.endswith("/condition"):
                copy_id = path[len("/api/copies/") : -len("/condition")].strip("/")
                services.update_condition(copy_id, data.get("condition"))
                self._send_json({"ok": True})
            else:
                self._send_json({"error": "Endpoint not found."}, status=404)

        self._handle_api(route)

    def do_PUT(self):  # noqa: N802
        path = urlparse(self.path).path

        def route():
            data = self._read_json_body()
            if path == "/api/theme":
                theme = services.set_theme(data.get("theme"))
                self._send_json({"theme": theme})
            else:
                self._send_json({"error": "Endpoint not found."}, status=404)

        self._handle_api(route)

    def do_DELETE(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query, keep_blank_values=True)

        def route():
            if path == "/api/books":
                serial_no = qs.get("serial_no", [""])[0]
                deleted = services.delete_book(serial_no)
                self._send_json(deleted)
            else:
                self._send_json({"error": "Endpoint not found."}, status=404)

        self._handle_api(route)


class VercelHandler(KathaVaultAPIMixin, BaseHTTPRequestHandler):
    """Vercel serverless Python handler for /api/* routes."""

    def do_GET(self):  # noqa: N802
        self.handle_api_get()


class KathaVaultHandler(KathaVaultAPIMixin, SimpleHTTPRequestHandler):
    """Local development handler serving allowed static files and /api/*."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(config.BASE_DIR), **kwargs)

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            self.handle_api_get()
            return

        if path in _PAGE_REDIRECTS:
            self.send_response(302)
            self.send_header("Location", _PAGE_REDIRECTS[path])
            self.end_headers()
            return

        if path in _ALLOWED_STATIC:
            self.path = path
            super().do_GET()
            return

        self.send_error(404, "Not found")


def create_server(
    host: str = config.HOST,
    port: int = config.PORT,
    db_path: Path | str = config.DB_PATH,
) -> ThreadingHTTPServer:
    """Initialize database and create a configured local ThreadingHTTPServer."""
    config.DB_PATH = Path(db_path)
    database.init_db(config.DB_PATH)
    return ThreadingHTTPServer((host, port), KathaVaultHandler)


def main():
    parser = argparse.ArgumentParser(description="Run the KathaVault server.")
    parser.add_argument("--host", default=config.HOST, help="Bind host")
    parser.add_argument("--port", type=int, default=config.PORT, help="Bind port")
    args = parser.parse_args()

    httpd = create_server(args.host, args.port)
    backend = "PostgreSQL (DATABASE_URL)" if config.get_database_url() else f"SQLite ({config.DB_PATH})"
    print(f"KathaVault server running at http://{args.host}:{args.port}/")
    print(f"Using database: {backend}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
