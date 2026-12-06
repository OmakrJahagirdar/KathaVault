"""History, CSV export and optional admin login (set LIBRARY_ADMIN_PASSWORD to enable)."""
import csv, hashlib, hmac, io, os, time
from dataclasses import asdict
from pathlib import Path
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

WEB_DIR = Path(__file__).resolve().parent
COOKIE = "kv_session"
MAX_FAILS, WINDOW = 5, 300  # 5 wrong passwords per 5 minutes per client
_fails = {}  # client ip -> [timestamps]; per server instance (resets on cold start)


def _client(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?"))


def _recent_fails(ip: str):
    now = time.time()
    _fails[ip] = [s for s in _fails.get(ip, []) if now - s < WINDOW]
    return _fails[ip]


def _is_https(request: Request) -> bool:
    return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"


def _password() -> str:
    return os.environ.get("LIBRARY_ADMIN_PASSWORD", "")


def _token(pw: str) -> str:
    return hmac.new(pw.encode(), b"kathavault-session", hashlib.sha256).hexdigest()


def is_authed(request: Request) -> bool:
    pw = _password()
    return (not pw) or hmac.compare_digest(request.cookies.get(COOKIE, ""), _token(pw))


async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if is_authed(request) or path in ("/login", "/api/login", "/api/health") or path.startswith("/static/"):
        return await call_next(request)
    if path.startswith("/api/"):
        return JSONResponse(status_code=401, content={"detail": "Login required."})
    return RedirectResponse("/login")


class LoginRequest(BaseModel):
    password: str


def _csv(rows, header, name):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        # prefix risky cells so spreadsheets do not run them as formulas
        w.writerow([("'" + c) if isinstance(c, str) and c[:1] in "=+-@" else c for c in r])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


def build_router(get_services, issue_payload) -> APIRouter:
    r = APIRouter()

    @r.get("/login", response_class=HTMLResponse)
    def login_page():
        return HTMLResponse((WEB_DIR / "login.html").read_text(encoding="utf-8"))

    @r.post("/api/login")
    def login(body: LoginRequest, request: Request):
        pw = _password()
        ip = _client(request)
        if pw and len(_recent_fails(ip)) >= MAX_FAILS:
            return JSONResponse(status_code=429, content={"detail": "Too many attempts. Try again in a few minutes."})
        if pw and not hmac.compare_digest(body.password, pw):
            _recent_fails(ip).append(time.time())
            return JSONResponse(status_code=401, content={"detail": "Wrong password."})
        _fails.pop(ip, None)
        resp = JSONResponse({"ok": True})
        if pw:
            resp.set_cookie(COOKIE, _token(pw), httponly=True, samesite="lax", secure=_is_https(request), max_age=60 * 60 * 12)
        return resp

    @r.post("/api/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE)
        return resp

    @r.get("/api/auth")
    def auth_status(request: Request):
        return {"required": bool(_password()), "authed": is_authed(request)}

    @r.get("/history", response_class=HTMLResponse)
    def history_page():
        return HTMLResponse((WEB_DIR / "history.html").read_text(encoding="utf-8"))

    @r.get("/api/history")
    def history(q: str = "", status: str = "all", services=Depends(get_services)):
        today = services.issues.today
        out = []
        for i in services.issues.list_history(q, status):
            d = issue_payload(i, today)
            d["returned"] = i.return_date is not None
            if d["returned"]:
                d["days_overdue"], d["status_text"] = 0, "Returned"
            out.append(d)
        return out

    @r.get("/api/export/books.csv")
    def export_books(services=Depends(get_services)):
        rows = [(b.serial_no, b.title, b.author, b.book_type, b.total_copies, b.issued_copies, b.available_copies)
                for b in services.books.search_books("", "Serial No. (Asc)")]
        return _csv(rows, ["Serial", "Title", "Author", "Type", "Copies", "Issued", "Available"], "books.csv")

    @r.get("/api/export/history.csv")
    def export_history(services=Depends(get_services)):
        rows = [(i.issue_id, i.serial_no, i.title, i.borrower, i.issue_date, i.due_date, i.return_date or "")
                for i in services.issues.list_history()]
        return _csv(rows, ["Loan", "Serial", "Title", "Borrower", "Issued", "Due", "Returned"], "history.csv")

    return r
