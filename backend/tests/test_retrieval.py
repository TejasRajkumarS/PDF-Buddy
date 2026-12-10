from __future__ import annotations

from app.retrieval import query


class FakeTable:
    def __init__(self, count: int = 1) -> None:
        self._count = count

    def count_rows(self) -> int:
        return self._count


def make_row(row_id: str, distance: float | None = None, **overrides) -> dict:
    row = {
        "id": row_id,
        "doc_id": f"doc-{row_id}",
        "filename": f"{row_id}.txt",
        "page": 1,
        "section": "Page 1",
        "chunk_index": 0,
        "text": f"text {row_id}",
        "collection_id": "",
        "_distance": distance,
    }
    row.update(overrides)
    return row


def stub_search(monkeypatch, vector_rows: list[dict], fts_rows: list[dict]) -> None:
    monkeypatch.setattr(query, "ensure_table", lambda *args, **kwargs: FakeTable())
    monkeypatch.setattr(query, "embed_query", lambda question, **kwargs: [0.0, 0.0])
    monkeypatch.setattr(
        query,
        "_vector_search",
        lambda table, vector, limit, where: vector_rows,
    )
    monkeypatch.setattr(
        query,
        "_fts_search",
        lambda table, text, limit, where: fts_rows,
    )


def test_reciprocal_rank_fusion_orders_shared_results_first(monkeypatch) -> None:
    stub_search(
        monkeypatch,
        vector_rows=[make_row("a", 0.1), make_row("b", 0.2)],
        fts_rows=[make_row("b"), make_row("c")],
    )

    chunks = query.retrieve("question", top_k=3)

    assert [chunk.id for chunk in chunks] == ["b", "a", "c"]
    assert chunks[0].score > chunks[1].score
    assert chunks[0].filename == "b.txt"
    assert chunks[0].collection_id is None


def test_relevance_gate_rejects_weak_vector_only_results(monkeypatch) -> None:
    stub_search(monkeypatch, vector_rows=[make_row("a", 0.5)], fts_rows=[])

    assert query.retrieve("question", top_k=3) == []


def test_relevance_gate_keeps_close_vector_results(monkeypatch) -> None:
    stub_search(monkeypatch, vector_rows=[make_row("a", 0.42)], fts_rows=[])

    assert [chunk.id for chunk in query.retrieve("question", top_k=3)] == ["a"]


def test_full_text_results_bypass_the_distance_gate(monkeypatch) -> None:
    stub_search(
        monkeypatch,
        vector_rows=[make_row("a", 0.9)],
        fts_rows=[make_row("b")],
    )

    assert {chunk.id for chunk in query.retrieve("question", top_k=3)} == {"a", "b"}


def test_empty_table_returns_nothing(monkeypatch) -> None:
    monkeypatch.setattr(query, "ensure_table", lambda *args, **kwargs: FakeTable(count=0))

    assert query.retrieve("question", top_k=3) == []


def test_filter_clauses_are_built_from_scope() -> None:
    assert query._build_filter() is None
    assert query._build_filter(["a", "b"]) == "doc_id IN ('a', 'b')"
    assert query._build_filter(None, "c") == "collection_id = 'c'"
    assert query._build_filter(["a"], "c") == "doc_id IN ('a') AND collection_id = 'c'"


def test_filter_strips_quotes_from_ids() -> None:
    clause = query._build_filter(["a' OR '1'='1"])

    assert clause == "doc_id IN ('a OR 1=1')"
    assert "' OR '" not in clause


def test_rerank_can_reorder_candidates(monkeypatch) -> None:
    stub_search(monkeypatch, vector_rows=[make_row("a", 0.1)], fts_rows=[])
    calls: list[tuple[str, int]] = []

    def fake_rerank(question, chunks, top_k):
        calls.append((question, top_k))
        return list(reversed(chunks))

    monkeypatch.setattr("app.retrieval.rerank.rerank_chunks", fake_rerank)

    chunks = query.retrieve("question", top_k=1, rerank=True)

    assert calls == [("question", 1)]
    assert [chunk.id for chunk in chunks] == ["a"]
