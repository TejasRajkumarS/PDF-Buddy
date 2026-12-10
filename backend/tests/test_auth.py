from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import (
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    clear_login_failures,
    create_session_token,
    login_retry_after,
    record_login_failure,
    validate_auth,
    verify_session_token,
)
from app.config import settings


@pytest.fixture()
def password_mode(monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "password")
    monkeypatch.setattr(settings, "app_password", "correct horse")
    monkeypatch.setattr(settings, "session_secret", "s" * 48)
    clear_login_failures()
    yield
    clear_login_failures()


def test_local_mode_reports_authenticated(client: TestClient) -> None:
    response = client.get("/api/auth/session")
    session = response.json()

    assert session == {"auth_mode": "local", "authenticated": True}
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/stats").status_code == 200


def test_password_mode_blocks_api_without_a_session(client: TestClient, password_mode) -> None:
    session = client.get("/api/auth/session").json()

    assert session == {"auth_mode": "password", "authenticated": False}
    assert client.get("/api/settings").status_code == 401
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/health").status_code == 200


def test_password_login_sets_cookie_and_opens_api(client: TestClient, password_mode) -> None:
    response = client.post("/api/auth/login", json={"password": "correct horse"})

    assert response.status_code == 200
    assert response.json() == {"auth_mode": "password", "authenticated": True}
    cookie = response.headers["set-cookie"]
    assert SESSION_COOKIE in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Secure" not in cookie

    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/auth/session").json()["authenticated"] is True


def test_wrong_password_is_rejected(client: TestClient, password_mode) -> None:
    response = client.post("/api/auth/login", json={"password": "wrong"})

    assert response.status_code == 401
    assert response.json()["detail"] == "That password is not correct."
    assert "set-cookie" not in response.headers
    assert client.get("/api/settings").status_code == 401


def test_login_is_disabled_in_local_mode(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"password": "anything"})

    assert response.status_code == 400


def test_logout_clears_the_session(client: TestClient, password_mode) -> None:
    client.post("/api/auth/login", json={"password": "correct horse"})
    assert client.get("/api/settings").status_code == 200

    response = client.post("/api/auth/logout")

    assert response.status_code == 204
    assert client.get("/api/settings").status_code == 401


def test_tampered_and_expired_tokens_are_rejected(password_mode) -> None:
    token = create_session_token(now=1_000_000)

    assert verify_session_token(token, now=1_000_000)
    assert not verify_session_token(f"{token}x", now=1_000_000)
    assert not verify_session_token(token, now=1_000_000 + SESSION_TTL_SECONDS + 1)
    assert not verify_session_token(token, now=1_000_000 - 301)
    assert not verify_session_token("not-a-token", now=1_000_000)
    assert not verify_session_token(None, now=1_000_000)


def test_password_mode_requires_secrets(monkeypatch) -> None:
    monkeypatch.setattr(settings, "auth_mode", "password")

    monkeypatch.setattr(settings, "app_password", None)
    monkeypatch.setattr(settings, "session_secret", "s" * 48)
    with pytest.raises(RuntimeError, match="APP_PASSWORD"):
        validate_auth()

    monkeypatch.setattr(settings, "app_password", "secret")
    monkeypatch.setattr(settings, "session_secret", "s" * 48)
    with pytest.raises(RuntimeError, match="APP_PASSWORD"):
        validate_auth()

    monkeypatch.setattr(settings, "app_password", "a long enough password")
    monkeypatch.setattr(settings, "session_secret", "short")
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        validate_auth()

    monkeypatch.setattr(settings, "session_secret", None)
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        validate_auth()


def test_login_throttle_blocks_repeated_failures(client: TestClient, password_mode) -> None:
    for _ in range(5):
        assert client.post("/api/auth/login", json={"password": "wrong"}).status_code == 401

    blocked = client.post("/api/auth/login", json={"password": "correct horse"})

    assert blocked.status_code == 429
    assert "Too many attempts" in blocked.json()["detail"]
    assert int(blocked.headers["retry-after"]) > 0

    clear_login_failures()
    assert client.post("/api/auth/login", json={"password": "correct horse"}).status_code == 200


def test_login_throttle_is_per_source(password_mode) -> None:
    for _ in range(5):
        record_login_failure(key="1.1.1.1")
    assert login_retry_after(key="1.1.1.1") > 0
    assert login_retry_after(key="2.2.2.2") == 0


def test_changing_password_revokes_sessions(password_mode, monkeypatch) -> None:
    token = create_session_token()
    assert verify_session_token(token)
    monkeypatch.setattr(settings, "app_password", "a different long password")
    assert not verify_session_token(token)
