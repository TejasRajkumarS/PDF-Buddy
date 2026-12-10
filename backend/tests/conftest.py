from __future__ import annotations

# Environment variables must be set before the app modules load.
# ruff: noqa: E402
import atexit
import hashlib
import os
import shutil
import tempfile
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="pdfbuddy-tests-"))
os.environ["DATA_DIR"] = str(TEST_DATA_DIR)
# No API key env var on purpose: keys only come from Settings in the app.
os.environ["CHAT_MODEL"] = "gemini/test-model"
os.environ["EMBEDDING_DIM"] = "1536"
os.environ["RERANK_ENABLED"] = "false"
os.environ["AUTH_MODE"] = "local"
os.environ["APP_PASSWORD"] = ""
os.environ["SESSION_SECRET"] = ""

atexit.register(shutil.rmtree, TEST_DATA_DIR, True)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401 - registers the tables on Base.metadata
from app.db import Base, get_db
from app.main import app
from app.models import Document


@pytest.fixture()
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
        test_client.close()


@pytest.fixture()
def make_document(
    session_factory: sessionmaker[Session],
) -> Callable[..., Document]:
    def _make(**overrides) -> Document:
        with session_factory() as db:
            document = Document(
                id=overrides.pop("id", uuid.uuid4().hex),
                filename=overrides.pop("filename", "notes.txt"),
                stored_name=overrides.pop("stored_name", f"{uuid.uuid4().hex}.txt"),
                mime_type=overrides.pop("mime_type", "text/plain"),
                size_bytes=overrides.pop("size_bytes", 11),
                sha256=overrides.pop("sha256", hashlib.sha256(uuid.uuid4().bytes).hexdigest()),
                status=overrides.pop("status", "ready"),
                **overrides,
            )
            db.add(document)
            db.commit()
            db.refresh(document)
            db.expunge(document)
            return document

    return _make
