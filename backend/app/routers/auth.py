from __future__ import annotations

import hmac
import math

from fastapi import APIRouter, HTTPException, Request, Response

from ..auth import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    clear_login_failures,
    create_session_token,
    login_retry_after,
    record_login_failure,
    session_authenticated,
)
from ..config import settings
from ..schemas import AuthSessionOut, LoginRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/session", response_model=AuthSessionOut)
def read_session(request: Request, response: Response) -> AuthSessionOut:
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionOut(
        auth_mode=settings.auth_mode,
        authenticated=session_authenticated(request),
    )


@router.post("/login", response_model=AuthSessionOut)
def login(payload: LoginRequest, request: Request, response: Response) -> AuthSessionOut:
    if settings.auth_mode != "password":
        raise HTTPException(status_code=400, detail="Password sign-in is not enabled.")

    source = request.client.host if request.client else "unknown"
    retry_after = login_retry_after(key=source)
    if retry_after:
        minutes = max(1, math.ceil(retry_after / 60))
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Try again in {minutes} minutes.",
            headers={"Retry-After": str(retry_after)},
        )

    password = settings.app_password or ""
    if not password or not hmac.compare_digest(
        payload.password.encode("utf-8"), password.encode("utf-8")
    ):
        record_login_failure(key=source)
        raise HTTPException(status_code=401, detail="That password is not correct.")

    clear_login_failures(source)
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )
    return AuthSessionOut(auth_mode=settings.auth_mode, authenticated=True)


@router.post("/logout", status_code=204)
def logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
