"""Signed cookie session for admin console (stdlib only)."""
from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from urllib.parse import parse_qs

from fastapi import Request
from fastapi.responses import RedirectResponse

from ..config import AppConfig

COOKIE_NAME = "hoshi_admin_session"
SESSION_TTL_SECONDS = 8 * 3600


def session_secret(cfg: AppConfig) -> bytes:
    material = f"hoshi-admin-session|{cfg.admin.username}|{cfg.admin.password}".encode("utf-8")
    return hashlib.sha256(material).digest()


def issue_session_value(cfg: AppConfig, username: str, now: float | None = None) -> str:
    issued_at = int(now if now is not None else time.time())
    expires_at = issued_at + SESSION_TTL_SECONDS
    payload = f"{username}|{expires_at}"
    sig = hmac.new(session_secret(cfg), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"


def parse_session_value(cfg: AppConfig, value: str | None, now: float | None = None) -> str | None:
    if not value:
        return None
    parts = value.split("|")
    if len(parts) != 3:
        return None
    username, expires_raw, sig = parts
    if not username or not expires_raw or not sig:
        return None
    try:
        expires_at = int(expires_raw)
    except ValueError:
        return None
    payload = f"{username}|{expires_at}"
    expected = hmac.new(session_secret(cfg), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None
    current = now if now is not None else time.time()
    if expires_at <= current:
        return None
    if not hmac.compare_digest(username, cfg.admin.username):
        return None
    return username


@dataclass(frozen=True)
class AdminSession:
    username: str


def read_admin_session(request: Request) -> AdminSession | None:
    cfg: AppConfig = request.app.state.cfg
    raw = request.cookies.get(COOKIE_NAME)
    username = parse_session_value(cfg, raw)
    if username is None:
        return None
    return AdminSession(username=username)


def require_admin_session(request: Request) -> AdminSession | RedirectResponse:
    session = read_admin_session(request)
    if session is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    return session


def set_session_cookie(response: RedirectResponse, cfg: AppConfig, username: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=issue_session_value(cfg, username),
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )


def clear_session_cookie(response: RedirectResponse) -> None:
    response.delete_cookie(key=COOKIE_NAME, path="/")


async def parse_urlencoded_form(request: Request) -> dict[str, str]:
    """Parse application/x-www-form-urlencoded without python-multipart."""
    body = (await request.body()).decode("utf-8", errors="replace")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}
