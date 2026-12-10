from __future__ import annotations

import logging
from dataclasses import dataclass

from ..ingestion.embed import embed_query
from .store import ensure_table

logger = logging.getLogger(__name__)

RRF_K = 60
MAX_VECTOR_DISTANCE = 0.42


@dataclass
class RetrievedChunk:
    id: str
    document_id: str
    filename: str
    page: int
    section: str
    chunk_index: int
    text: str
    score: float = 0.0
    collection_id: str | None = None


def _safe(value: str) -> str:
    # LanceDB/DataFusion string literals don't treat \' as an escape, so a
    # quote in an id would break out of the literal. Strip quotes outright.
    return value.replace("'", "")


def _build_filter(
    document_ids: list[str] | None = None, collection_id: str | None = None
) -> str | None:
    clauses: list[str] = []
    if document_ids:
        ids = ", ".join(f"'{_safe(doc_id)}'" for doc_id in document_ids)
        clauses.append(f"doc_id IN ({ids})")
    if collection_id:
        clauses.append(f"collection_id = '{_safe(collection_id)}'")
    return " AND ".join(clauses) if clauses else None


def _row_to_chunk(row: dict, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        id=row.get("id", ""),
        document_id=row.get("doc_id", ""),
        filename=row.get("filename", "Document"),
        page=int(row.get("page") or 1),
        section=row.get("section") or "",
        chunk_index=int(row.get("chunk_index") or 0),
        text=row.get("text", ""),
        score=score,
        collection_id=row.get("collection_id") or None,
    )


def _vector_search(
    table,
    vector: list[float],
    limit: int,
    where: str | None,
) -> list[dict]:
    query = table.search(vector, vector_column_name="vector")
    if where:
        query = query.where(where, prefilter=True)
    return query.limit(limit).to_list()


def _fts_search(table, text: str, limit: int, where: str | None) -> list[dict]:
    query = table.search(text, query_type="fts")
    if where:
        query = query.where(where, prefilter=True)
    return query.limit(limit).to_list()


def retrieve(
    question: str,
    top_k: int = 8,
    document_ids: list[str] | None = None,
    collection_id: str | None = None,
    rerank: bool = False,
    api_key: str | None = None,
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
) -> list[RetrievedChunk]:
    """Hybrid retrieval using vector search + full-text search fused with RRF."""

    table = ensure_table(embedding_dim)
    if table.count_rows() == 0:
        return []

    where = _build_filter(document_ids, collection_id)
    candidate_limit = max(top_k * 5, 25)
    vector = embed_query(question, api_key=api_key, model=embedding_model, dim=embedding_dim)

    fused: dict[str, dict] = {}
    best_distance: float | None = None
    try:
        for rank, row in enumerate(_vector_search(table, vector, candidate_limit, where)):
            distance = row.get("_distance")
            if distance is not None:
                best_distance = distance if best_distance is None else min(best_distance, distance)
            row_id = row.get("id")
            if not row_id:
                continue
            entry = fused.setdefault(row_id, {"row": row, "rrf": 0.0})
            entry["rrf"] += 1.0 / (RRF_K + rank + 1)
    except Exception:  # noqa: BLE001 - vector search is the primary path
        logger.exception("Vector search failed")
        raise

    fts_rows: list[dict] = []
    try:
        fts_rows = _fts_search(table, question, candidate_limit, where)
        for rank, row in enumerate(fts_rows):
            row_id = row.get("id")
            if not row_id:
                continue
            entry = fused.setdefault(row_id, {"row": row, "rrf": 0.0})
            entry["rrf"] += 1.0 / (RRF_K + rank + 1)
    except Exception:  # noqa: BLE001 - full-text search is an enhancement
        logger.warning("Full-text search unavailable; using vector results only", exc_info=True)

    if not fts_rows and best_distance is not None and best_distance > MAX_VECTOR_DISTANCE:
        logger.info("No relevant chunks found; best distance was %.3f", best_distance)
        return []

    ranked = sorted(fused.values(), key=lambda entry: entry["rrf"], reverse=True)
    candidates = [
        _row_to_chunk(entry["row"], round(entry["rrf"], 6))
        for entry in ranked[: max(top_k * 3, top_k)]
    ]
    if rerank:
        from .rerank import rerank_chunks

        return rerank_chunks(question, candidates, top_k)
    return candidates[:top_k]
