"""FastAPI application exposing KathaVault over HTTP + serving the web UI."""
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Union

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
from database.db_connection import get_database_path, is_postgres
from database.db_setup import initialize_database
from services.container import Services
from web import extras
from services.exceptions import (
    BusinessRuleError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)

WEB_DIR = Path(__file__).resolve().parent
INDEX_HTML = WEB_DIR / "index.html"
STATIC_DIR = WEB_DIR / "static"


# --------------------------------------------------------------------------
# Request schemas (validation rules live in services.validators)
# --------------------------------------------------------------------------
class AddBookRequest(BaseModel):
    serial_no: str
    title: str
    author: str
    book_type: str = config.DEFAULT_BOOK_TYPE
    copies: Union[int, str] = 1
    condition: str = config.DEFAULT_CONDITION


class AddCopiesRequest(BaseModel):
    count: Union[int, str] = 1
    condition: str = config.DEFAULT_CONDITION


class UpdateConditionRequest(BaseModel):
    condition: str


class IssueBookRequest(BaseModel):
    serial_no: str
    borrower: str
    days: Union[int, str] = config.DEFAULT_LOAN_DAYS


class ReturnBookRequest(BaseModel):
    condition: str = config.DEFAULT_CONDITION


class ThemeRequest(BaseModel):
    theme: str


def _issue_payload(issue, today: date) -> dict:
    data = asdict(issue)
    data["days_overdue"] = issue.days_overdue(today)
    data["days_remaining"] = issue.days_remaining(today)
    data["status_text"] = issue.status_text(today)
    return data


def create_app(services_factory: Callable[[], Services] = Services.create) -> FastAPI:
    """Build and configure the FastAPI application."""
    initialized_targets = set()

    def ensure_db_ready():
        target = (
            ("pg", config.DATABASE_URL)
            if is_postgres()
            else ("sqlite", str(get_database_path()))
        )
        if target not in initialized_targets:
            initialize_database()
            initialized_targets.add(target)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        ensure_db_ready()
        yield

    application = FastAPI(
        title=config.APP_NAME,
        version=config.APP_VERSION,
        lifespan=lifespan,
    )

    def get_services() -> Services:
        ensure_db_ready()
        return services_factory()

    # ------------------------------------------------------------------
    # Error mapping from service-layer exceptions to HTTP status codes
    # ------------------------------------------------------------------
    @application.exception_handler(ValidationError)
    async def _validation_err(_req: Request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(NotFoundError)
    async def _not_found_err(_req: Request, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(BusinessRuleError)
    async def _rule_err(_req: Request, exc: BusinessRuleError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(DatabaseError)
    async def _db_err(_req: Request, exc: DatabaseError):
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    # ------------------------------------------------------------------
    # Web UI + metadata
    # ------------------------------------------------------------------
    @application.get("/", response_class=HTMLResponse)
    def index():
        return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))

    @application.get("/api/health")
    def health():
        return {
            "status": "ok",
            "app": config.APP_NAME,
            "version": config.APP_VERSION,
            "backend": "postgresql" if is_postgres() else "sqlite",
        }

    @application.get("/api/meta")
    def meta(services: Services = Depends(get_services)):
        today = services.issues.today
        return {
            "app_name": config.APP_NAME,
            "app_version": config.APP_VERSION,
            "today": today.isoformat(),
            "today_display": today.strftime("%A, %d %B %Y"),
            "book_types": list(config.BOOK_TYPES),
            "conditions": list(config.CONDITIONS),
            "sort_options": list(config.SORT_OPTIONS.keys()),
            "default_sort": config.DEFAULT_SORT,
            "default_condition": config.DEFAULT_CONDITION,
            "default_loan_days": config.DEFAULT_LOAN_DAYS,
            "min_loan_days": config.MIN_LOAN_DAYS,
            "max_loan_days": config.MAX_LOAN_DAYS,
            "max_copies_per_action": config.MAX_COPIES_PER_ACTION,
            "due_soon_days": config.DUE_SOON_DAYS,
            "theme": services.settings.get_theme(),
        }

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    @application.get("/api/dashboard")
    def dashboard(services: Services = Depends(get_services)):
        today = services.issues.today
        return {
            "today": today.isoformat(),
            "today_display": today.strftime("%A, %d %B %Y"),
            "stats": asdict(services.stats.get_stats()),
            "overdue": [_issue_payload(i, today) for i in services.issues.list_overdue()],
            "due_soon": [_issue_payload(i, today) for i in services.issues.list_due_soon()],
        }

    # ------------------------------------------------------------------
    # Books
    # ------------------------------------------------------------------
    @application.get("/api/books")
    def list_books(
        q: str = "",
        sort_by: str = config.DEFAULT_SORT,
        services: Services = Depends(get_services),
    ):
        return [asdict(b) for b in services.books.search_books(q, sort_by)]

    @application.get("/api/books/{serial_no}")
    def get_book_availability(
        serial_no: str,
        days: Union[int, str] = config.DEFAULT_LOAN_DAYS,
        services: Services = Depends(get_services),
    ):
        summary = services.books.get_availability(serial_no)
        if summary is None:
            raise NotFoundError(f"No book with serial no. '{serial_no}'.")
        payload = asdict(summary)
        try:
            due = services.issues.compute_due_date(days)
            payload["preview_due_date"] = due.isoformat()
        except ValidationError:
            payload["preview_due_date"] = (
                services.issues.today + timedelta(days=config.DEFAULT_LOAN_DAYS)
            ).isoformat()
        return payload

    @application.post("/api/books", status_code=201)
    def add_book(body: AddBookRequest, services: Services = Depends(get_services)):
        book = services.books.add_book(
            body.serial_no,
            body.title,
            body.author,
            body.book_type,
            body.copies,
            body.condition,
        )
        return asdict(book)

    @application.delete("/api/books/{serial_no}")
    def delete_book(serial_no: str, services: Services = Depends(get_services)):
        book = services.books.delete_book(serial_no)
        return asdict(book)

    @application.post("/api/books/{serial_no}/copies", status_code=201)
    def add_book_copies(
        serial_no: str,
        body: AddCopiesRequest,
        services: Services = Depends(get_services),
    ):
        added = services.copies.add_copies(serial_no, body.count, body.condition)
        return {"added": added}

    # ------------------------------------------------------------------
    # Issues (Loans)
    # ------------------------------------------------------------------
    @application.get("/api/issues")
    def list_issues(services: Services = Depends(get_services)):
        today = services.issues.today
        return [_issue_payload(i, today) for i in services.issues.list_active_issues()]

    @application.post("/api/issues", status_code=201)
    def issue_book(body: IssueBookRequest, services: Services = Depends(get_services)):
        receipt = services.issues.issue_book(body.serial_no, body.borrower, body.days)
        return asdict(receipt)

    @application.post("/api/issues/{issue_id}/return")
    def return_book(
        issue_id: int,
        body: ReturnBookRequest,
        services: Services = Depends(get_services),
    ):
        services.issues.return_book(issue_id, body.condition)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Copies & Settings
    # ------------------------------------------------------------------
    @application.get("/api/copies")
    def list_copies(services: Services = Depends(get_services)):
        return [asdict(c) for c in services.copies.list_copies()]

    @application.patch("/api/copies/{copy_id}/condition")
    def update_copy_condition(
        copy_id: int,
        body: UpdateConditionRequest,
        services: Services = Depends(get_services),
    ):
        services.copies.update_condition(copy_id, body.condition)
        return {"ok": True}

    @application.get("/api/settings/theme")
    def get_theme(services: Services = Depends(get_services)):
        return {"theme": services.settings.get_theme()}

    @application.put("/api/settings/theme")
    def set_theme(body: ThemeRequest, services: Services = Depends(get_services)):
        services.settings.set_theme(body.theme)
        return {"theme": services.settings.get_theme()}

    application.middleware("http")(extras.auth_middleware)
    application.include_router(extras.build_router(get_services, _issue_payload))
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return application


app = create_app()
