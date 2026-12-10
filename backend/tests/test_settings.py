from __future__ import annotations

import json

import pytest

from app.models import AppSetting
from app.retrieval.query import RetrievedChunk
from app.settings_store import get_api_key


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


def test_no_key_until_the_user_saves_one(client) -> None:
    response = client.get("/api/settings")

    assert response.status_code == 200
    body = response.json()
    assert body["api_key_set"] is False
    assert body["provider"] == "gemini"
    assert body["chat_model"] == "gemini/test-model"
    assert body["embedding_model"] == "gemini/gemini-embedding-001"
    assert body["embedding_dim"] == 1536
    assert "api_key" not in body


def test_user_can_save_replace_and_remove_their_own_key(client, session_factory) -> None:
    saved = client.put("/api/settings", json={"api_key": "  user-key-123  "})
    assert saved.status_code == 200
    body = saved.json()
    assert body["api_key_set"] is True
    assert "user-key-123" not in saved.text

    fetched = client.get("/api/settings")
    assert fetched.json()["api_key_set"] is True
    assert "user-key-123" not in fetched.text

    with session_factory() as db:
        assert get_api_key(db) == "user-key-123"

    replaced = client.put("/api/settings", json={"api_key": "user-key-456"})
    assert replaced.json()["api_key_set"] is True
    with session_factory() as db:
        assert get_api_key(db) == "user-key-456"

    removed = client.put("/api/settings", json={"api_key": ""})
    assert removed.status_code == 200
    assert removed.json()["api_key_set"] is False
    with session_factory() as db:
        assert get_api_key(db) is None


def test_legacy_gemini_key_row_is_migrated(client, session_factory) -> None:
    with session_factory() as db:
        db.add(AppSetting(key="gemini_api_key", value=json.dumps("legacy-key-123")))
        db.commit()

    assert client.get("/api/settings").json()["api_key_set"] is True
    with session_factory() as db:
        assert get_api_key(db) == "legacy-key-123"

    client.put("/api/settings", json={"api_key": "new-key-456"})
    with session_factory() as db:
        assert get_api_key(db) == "new-key-456"
        assert db.get(AppSetting, "gemini_api_key") is None


def test_saving_other_settings_keeps_the_saved_key(client, session_factory) -> None:
    client.put("/api/settings", json={"api_key": "user-key-123"})

    response = client.put("/api/settings", json={"retrieval_top_k": 4})

    assert response.status_code == 200
    assert response.json()["api_key_set"] is True
    with session_factory() as db:
        assert get_api_key(db) == "user-key-123"


def test_provider_and_models_are_editable(client) -> None:
    response = client.put(
        "/api/settings",
        json={
            "provider": "openai",
            "chat_model": "openai/gpt-4o-mini",
            "embedding_model": "openai/text-embedding-3-small",
            "embedding_dim": 1536,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "openai"
    assert body["chat_model"] == "openai/gpt-4o-mini"
    assert body["embedding_model"] == "openai/text-embedding-3-small"
    assert body["embedding_dim"] == 1536


def test_openrouter_model_ids_with_extra_segments_are_accepted(client) -> None:
    response = client.put(
        "/api/settings",
        json={
            "provider": "openrouter",
            "chat_model": "openrouter/google/gemini-2.0-flash-001",
            "embedding_model": "openrouter/openai/text-embedding-3-small",
        },
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "openrouter"


def test_nvidia_preset_values_are_accepted(client) -> None:
    response = client.put(
        "/api/settings",
        json={
            "provider": "nvidia",
            "chat_model": "nvidia_nim/meta/llama-3.1-8b-instruct",
            "embedding_model": "nvidia_nim/snowflake/arctic-embed-l",
            "embedding_dim": 1024,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "nvidia"
    assert body["chat_model"] == "nvidia_nim/meta/llama-3.1-8b-instruct"
    assert body["embedding_model"] == "nvidia_nim/snowflake/arctic-embed-l"
    assert body["embedding_dim"] == 1024


def test_provider_is_derived_from_a_nvidia_nim_chat_model(client) -> None:
    response = client.put(
        "/api/settings",
        json={"chat_model": "nvidia_nim/meta/llama-3.3-70b-instruct"},
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "nvidia"


def test_invalid_provider_model_and_dim_are_rejected(client) -> None:
    assert client.put("/api/settings", json={"provider": "anthropic"}).status_code == 422
    assert client.put("/api/settings", json={"chat_model": "gpt-4o-mini"}).status_code == 422
    assert (
        client.put("/api/settings", json={"embedding_model": "text-embedding-3-small"}).status_code
        == 422
    )
    assert client.put("/api/settings", json={"embedding_dim": 0}).status_code == 422
    assert client.put("/api/settings", json={"embedding_dim": 8192}).status_code == 422


def test_key_with_spaces_is_rejected(client) -> None:
    response = client.put("/api/settings", json={"api_key": "user key 123"})

    assert response.status_code == 422
    assert client.get("/api/settings").json()["api_key_set"] is False


def test_chat_uses_the_saved_user_key_and_embedding_settings(
    client, session_factory, monkeypatch
) -> None:
    client.put(
        "/api/settings",
        json={
            "provider": "openai",
            "chat_model": "openai/gpt-4o-mini",
            "embedding_model": "openai/text-embedding-3-small",
            "embedding_dim": 1536,
            "api_key": "user-key-123",
        },
    )
    conversation = client.post("/api/conversations", json={}).json()
    seen: dict[str, object] = {}

    monkeypatch.setattr("app.routers.conversations.SessionLocal", session_factory)
    monkeypatch.setattr(
        "app.routers.conversations.retrieve",
        lambda *args, **kwargs: seen.update(retrieve_kwargs=kwargs) or [make_chunk()],
    )

    async def fake_stream(model, messages, api_key, usage):
        seen["model"] = model
        seen["api_key"] = api_key
        yield "Hello"

    monkeypatch.setattr("app.routers.conversations.stream_completion", fake_stream)

    response = client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "When is the renewal?"},
    )

    assert response.status_code == 200
    assert [kind for kind, _ in parse_events(response.text)] == [
        "sources",
        "delta",
        "done",
    ]
    assert seen["model"] == "openai/gpt-4o-mini"
    assert seen["api_key"] == "user-key-123"
    retrieve_kwargs = seen["retrieve_kwargs"]
    assert retrieve_kwargs["api_key"] == "user-key-123"
    assert retrieve_kwargs["embedding_model"] == "openai/text-embedding-3-small"
    assert retrieve_kwargs["embedding_dim"] == 1536


def _fake_embedding_response(dim: int):
    class FakeResponse:
        data = [{"index": 0, "embedding": [0.0] * dim}]

    return FakeResponse()


def test_embeddings_use_the_given_key_model_and_dim(monkeypatch) -> None:
    from app.ingestion import embed as embed_module

    seen: dict[str, object] = {}

    def fake_embedding(**kwargs):
        seen.update(kwargs)
        return _fake_embedding_response(1536)

    monkeypatch.setattr("litellm.embedding", fake_embedding)

    vectors = embed_module.embed_texts(
        ["hello"],
        api_key="user-key-123",
        model="openai/text-embedding-3-small",
        dim=1536,
    )

    assert len(vectors) == 1
    assert seen["api_key"] == "user-key-123"
    assert seen["model"] == "openai/text-embedding-3-small"
    assert seen["dimensions"] == 1536
    # OpenAI does not take the Gemini-only task_type argument.
    assert "task_type" not in seen


def test_gemini_embeddings_pass_task_type(monkeypatch) -> None:
    from app.ingestion import embed as embed_module

    seen: dict[str, object] = {}

    def fake_embedding(**kwargs):
        seen.update(kwargs)
        return _fake_embedding_response(1536)

    monkeypatch.setattr("litellm.embedding", fake_embedding)

    embed_module.embed_texts(
        ["hello"],
        api_key="user-key-123",
        model="gemini/gemini-embedding-001",
        dim=1536,
    )

    assert seen["task_type"] == "RETRIEVAL_DOCUMENT"
    assert seen["dimensions"] == 1536


def test_nvidia_embeddings_send_no_dimensions_or_task_type(monkeypatch) -> None:
    from app.ingestion import embed as embed_module

    seen: dict[str, object] = {}

    def fake_embedding(**kwargs):
        seen.update(kwargs)
        return _fake_embedding_response(1024)

    monkeypatch.setattr("litellm.embedding", fake_embedding)

    vectors = embed_module.embed_texts(
        ["hello"],
        api_key="nvidia-test-key",
        model="nvidia_nim/snowflake/arctic-embed-l",
        dim=1024,
    )

    assert len(vectors) == 1
    assert seen["api_key"] == "nvidia-test-key"
    assert seen["model"] == "nvidia_nim/snowflake/arctic-embed-l"
    assert "dimensions" not in seen
    assert "task_type" not in seen


def test_embeddings_without_a_saved_key_fail_with_settings_guidance(monkeypatch) -> None:
    from app.ingestion import embed as embed_module
    from app.ingestion.embed import EmbeddingError

    monkeypatch.setattr(
        embed_module,
        "_resolve_embedding_config",
        lambda *args, **kwargs: (None, "gemini/gemini-embedding-001", 1536),
    )

    with pytest.raises(EmbeddingError, match="Settings"):
        embed_module.embed_texts(["hello"])


def test_chunk_table_is_recreated_when_dimension_changes(monkeypatch, tmp_path) -> None:
    from app.retrieval import store

    monkeypatch.setattr(store.settings, "data_dir", tmp_path)

    def dim_of(table) -> int | None:
        size = getattr(table.schema.field("vector").type, "list_size", None)
        return int(size) if size is not None else None

    table = store.ensure_table(1536)
    assert dim_of(table) == 1536

    recreated = store.ensure_table(768)
    assert dim_of(recreated) == 768
    assert recreated.count_rows() == 0
