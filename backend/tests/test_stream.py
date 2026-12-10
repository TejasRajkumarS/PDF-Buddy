from __future__ import annotations

import json

from sqlalchemy import func, select

from app.llm.chat import NO_SOURCES_ANSWER
from app.models import UsageEvent
from app.retrieval.query import RetrievedChunk


def make_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        id="doc:0",
        document_id="doc",
        filename="notes.txt",
        page=2,
        section="Page 2",
        chunk_index=0,
        text="The renewal date is March 14, 2027.",
        score=0.5,
    )


def parse_events(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    event: str | None = None
    for line in text.splitlines():
        if line.startswith("event:"):
            event = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and event:
            events.append((event, json.loads(line.split(":", 1)[1].strip())))
    return events


def patch_chat(
    monkeypatch,
    session_factory,
    chunks: list[RetrievedChunk],
    pieces: list[str],
) -> None:
    monkeypatch.setattr("app.routers.conversations.SessionLocal", session_factory)
    monkeypatch.setattr(
        "app.routers.conversations.get_api_key", lambda db: "test-key"
    )
    monkeypatch.setattr(
        "app.routers.conversations.retrieve",
        lambda *args, **kwargs: chunks,
    )

    async def fake_stream(model, messages, api_key, usage):
        usage.prompt_tokens = 11
        usage.completion_tokens = 4
        for piece in pieces:
            yield piece

    monkeypatch.setattr("app.routers.conversations.stream_completion", fake_stream)


def test_stream_returns_sources_deltas_and_done(client, session_factory, monkeypatch) -> None:
    conversation = client.post("/api/conversations", json={}).json()
    patch_chat(monkeypatch, session_factory, [make_chunk()], ["Hello ", "world"])

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "When is the renewal?"},
    )

    assert response.status_code == 200
    events = parse_events(response.text)
    assert [kind for kind, _ in events] == ["sources", "delta", "delta", "done"]

    sources = events[0][1]["sources"]
    assert sources[0]["document_name"] == "notes.txt"
    assert sources[0]["page"] == 2

    assert "".join(data["text"] for kind, data in events if kind == "delta") == "Hello world"

    done = events[-1][1]
    assert done["title"] == "When is the renewal?"
    assert done["message"]["content"] == "Hello world"
    assert done["message"]["prompt_tokens"] == 11
    assert done["message"]["completion_tokens"] == 4
    assert done["message"]["sources"][0]["document_id"] == "doc"

    detail = client.get(f"/api/conversations/{conversation['id']}").json()
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]

    with session_factory() as db:
        usage = db.scalar(select(UsageEvent))
    assert usage is not None
    assert usage.prompt_tokens == 11


def test_stream_answers_without_sources_without_calling_the_model(
    client, session_factory, monkeypatch
) -> None:
    conversation = client.post("/api/conversations", json={}).json()
    patch_chat(monkeypatch, session_factory, [], [])

    def unexpected_call(*args, **kwargs):
        raise AssertionError("The model should not be called without sources")

    monkeypatch.setattr("app.routers.conversations.stream_completion", unexpected_call)

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "What is the capital of France?"},
    )

    assert response.status_code == 200
    events = parse_events(response.text)
    assert [kind for kind, _ in events] == ["sources", "delta", "done"]
    assert events[0][1]["sources"] == []
    assert events[1][1]["text"] == NO_SOURCES_ANSWER
    assert events[2][1]["message"]["content"] == NO_SOURCES_ANSWER
    assert events[2][1]["message"]["prompt_tokens"] == 0


def test_stream_reports_provider_errors_and_saves_the_message(
    client, session_factory, monkeypatch
) -> None:
    conversation = client.post("/api/conversations", json={}).json()
    patch_chat(monkeypatch, session_factory, [make_chunk()], [])

    async def failing_stream(model, messages, api_key, usage):
        raise RuntimeError("503 unavailable")
        yield ""  # pragma: no cover

    monkeypatch.setattr("app.routers.conversations.stream_completion", failing_stream)

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "When is the renewal?"},
    )

    assert response.status_code == 200
    events = parse_events(response.text)
    assert [kind for kind, _ in events] == ["sources", "error"]
    assert "busy" in events[-1][1]["message"]

    detail = client.get(f"/api/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["role"] == "assistant"
    assert "busy" in detail["messages"][-1]["content"]


def test_stream_requires_an_api_key(client, monkeypatch) -> None:
    conversation = client.post("/api/conversations", json={}).json()
    monkeypatch.setattr("app.routers.conversations.get_api_key", lambda db: None)

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "Hello"},
    )

    assert response.status_code == 400
    assert "Settings" in response.json()["detail"]
    assert ".env" in response.json()["detail"]


def test_stream_reports_retrieval_failures(client, monkeypatch) -> None:
    client.put("/api/settings", json={"api_key": "test-key"})
    conversation = client.post("/api/conversations", json={}).json()

    def broken_retrieve(*args, **kwargs):
        raise RuntimeError("index offline")

    monkeypatch.setattr("app.routers.conversations.retrieve", broken_retrieve)

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "Hello"},
    )

    assert response.status_code == 502
    assert "Could not search your library" in response.json()["detail"]


def test_stream_validates_conversation_and_content(client) -> None:
    conversation = client.post("/api/conversations", json={}).json()

    missing = client.post("/api/conversations/missing/messages/stream", json={"content": "Hello"})
    blank = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "   "},
    )

    assert missing.status_code == 404
    assert blank.status_code == 422


def test_usage_events_are_counted(client, session_factory) -> None:
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(UsageEvent)) == 0
