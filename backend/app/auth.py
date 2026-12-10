from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import HTTPException, Request, status

from .config import settings

SESSION_COOKIE = "pdfbuddy_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 30

MAX_LOGIN_FAILURES = 5
LOGIN_FAILURE_WINDOW = 15 * 60

_login_failures: dict[str, list[float]] = {}


def validate_auth() -> None:
    """Fail closed when password mode is missing its secrets."""

    if settings.auth_mode != "password":
        return
    if not settings.app_password or len(settings.app_password) < 12:
        raise RuntimeError("AUTH_MODE=password requires APP_PASSWORD with at least 12 characters.")
    if not settings.session_secret or len(settings.session_secret) < 32:
        raise RuntimeError(
            "AUTH_MODE=password requires SESSION_SECRET with at least 32 characters."
        )


def _signature(issued: str) -> str:
    # Bind tokens to the current password so changing it revokes old sessions.
    password_hash = hashlib.sha256((settings.app_password or "").encode("utf-8")).hexdigest()
    material = f"{settings.session_secret or ''}:{password_hash}".encode()
    return hmac.new(material, issued.encode("utf-8"), hashlib.sha256).hexdigest()


def create_session_token(now: int | None = None) -> str:
    issued = int(now if now is not None else time.time())
    payload = str(issued)
    return f"{payload}.{_signature(payload)}"


def verify_session_token(token: str | None, now: int | None = None) -> bool:
    if not token or not settings.session_secret:
        return False
    issued_raw, _, signature = token.partition(".")
    if not issued_raw.isdigit() or not signature:
        return False
    if not hmac.compare_digest(signature, _signature(issued_raw)):
        return False
    current = int(now if now is not None else time.time())
    age = current - int(issued_raw)
    return -300 <= age <= SESSION_TTL_SECONDS


def require_auth(request: Request) -> None:
    if settings.auth_mode == "local":
        return
    if verify_session_token(request.cookies.get(SESSION_COOKIE)):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sign in to continue.",
    )


def _prune_failures(now: float, key: str) -> None:
    failures = _login_failures.get(key)
    if not failures:
        return
    cutoff = now - LOGIN_FAILURE_WINDOW
    while failures and failures[0] < cutoff:
        failures.pop(0)
    if not failures:
        del _login_failures[key]


def login_retry_after(now: float | None = None, key: str = "") -> int:
    """Seconds until another password attempt from this source is allowed, or zero."""

    current = time.monotonic() if now is None else now
    _prune_failures(current, key)
    failures = _login_failures.get(key, [])
    if len(failures) < MAX_LOGIN_FAILURES:
        return 0
    return max(1, int(failures[0] + LOGIN_FAILURE_WINDOW - current))


def record_login_failure(now: float | None = None, key: str = "") -> None:
    current = time.monotonic() if now is None else now
    _login_failures.setdefault(key, []).append(current)
    _prune_failures(current, key)


def clear_login_failures(key: str | None = None) -> None:
    if key is None:
        _login_failures.clear()
    else:
        _login_failures.pop(key, None)


def session_authenticated(request: Request) -> bool:
    if settings.auth_mode == "local":
        return True
    return verify_session_token(request.cookies.get(SESSION_COOKIE))
