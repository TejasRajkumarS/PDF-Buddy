from __future__ import annotations

from app.llm.chat import (
    MAX_HISTORY_CHARS,
    MAX_SOURCE_CHARS,
    build_messages,
    build_source_block,
    build_title,
    describe_completion_error,
    is_transient_error,
    source_payload,
)
from app.retrieval.query import RetrievedChunk


def make_chunk(**overrides) -> RetrievedChunk:
    values = {
        "id": "doc:0",
        "document_id": "doc",
        "filename": "notes.txt",
        "page": 1,
        "section": "Page 1",
        "chunk_index": 0,
        "text": "A useful passage.",
        "score": 0.5,
    }
    values.update(overrides)
    return RetrievedChunk(**values)


def test_build_title_normalizes_and_truncates() -> None:
    assert build_title("  What   is\nthis?  ") == "What is this?"
    assert build_title("   ") == "New chat"

    title = build_title("word " * 30)
    assert len(title) == 60
    assert title.endswith("…")


def test_source_payload_truncates_the_snippet() -> None:
    payload = source_payload(make_chunk(text="word " * 200), 2)

    assert payload["index"] == 2
    assert payload["document_name"] == "notes.txt"
    assert payload["page"] == 1
    assert len(payload["snippet"]) <= 320
    assert payload["snippet"].endswith("…")


def test_source_block_includes_headers_and_caps_text() -> None:
    chunk = make_chunk(
        page=2,
        section="Intro",
        text="x" * (MAX_SOURCE_CHARS + 50),
    )
    block = build_source_block([chunk, make_chunk(id="doc:1", section="Page 1")])

    assert '[1] "notes.txt", page 2 (Intro)' in block
    assert '[2] "notes.txt", page 1' in block
    assert block.count("---") == 1
    assert "x" * MAX_SOURCE_CHARS + "…" in block


def test_build_messages_keeps_system_history_and_sources() -> None:
    history = [
        ("user" if index % 2 == 0 else "assistant", f"message {index}") for index in range(12)
    ]

    messages = build_messages("What is next?", [make_chunk()], history)

    assert messages[0]["role"] == "system"
    assert len(messages) == 10
    assert messages[1]["content"] == "message 4"
    assert messages[-1]["role"] == "user"
    assert "Sources:" in messages[-1]["content"]
    assert "Question: What is next?" in messages[-1]["content"]


def test_build_messages_skips_unknown_roles() -> None:
    messages = build_messages("Question", [make_chunk()], [("tool", "ignored"), ("user", "hello")])

    assert len(messages) == 3
    assert messages[1] == {"role": "user", "content": "hello"}


def test_build_messages_truncates_long_history() -> None:
    messages = build_messages("Question", [make_chunk()], [("user", "x" * 5000)])

    assert len(messages[1]["content"]) == MAX_HISTORY_CHARS


def test_transient_errors_are_classified() -> None:
    assert is_transient_error(RuntimeError("503 unavailable"))
    assert is_transient_error(RuntimeError("The model is overloaded"))
    assert not is_transient_error(RuntimeError("401 unauthorized"))


def test_completion_errors_are_described() -> None:
    assert "API key" in describe_completion_error(RuntimeError("invalid api key"))
    assert "rate limit" in describe_completion_error(RuntimeError("429 rate limit"))
    assert "busy" in describe_completion_error(RuntimeError("503 unavailable"))
    assert "not available" in describe_completion_error(RuntimeError("model not found"))
    assert describe_completion_error(RuntimeError("boom")) == (
        "The model request failed. Try again."
    )
