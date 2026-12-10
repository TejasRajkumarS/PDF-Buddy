from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING

from ..config import settings

if TYPE_CHECKING:
    from .query import RetrievedChunk

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_ranker = None


def _get_ranker():
    global _ranker
    if _ranker is None:
        from flashrank import Ranker

        _ranker = Ranker(cache_dir=str(settings.ranker_cache_dir))
    return _ranker


def rerank_chunks(question: str, chunks: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
    """Reorder fused candidates with FlashRank. Keep fusion order on failure."""

    if len(chunks) <= 1:
        return chunks[:top_k]

    try:
        from flashrank import RerankRequest

        request = RerankRequest(
            query=question,
            passages=[{"id": chunk.id, "text": chunk.text} for chunk in chunks],
        )
        with _lock:
            results = _get_ranker().rerank(request)
    except Exception:  # noqa: BLE001 - reranking is an enhancement
        logger.warning("Rerank failed; keeping fusion order", exc_info=True)
        return chunks[:top_k]

    by_id = {chunk.id: chunk for chunk in chunks}
    ordered: list[RetrievedChunk] = []
    for result in results:
        chunk = by_id.get(str(result.get("id")))
        if chunk is None:
            continue
        chunk.score = float(result.get("score") or 0.0)
        ordered.append(chunk)
        if len(ordered) >= top_k:
            break

    return ordered or chunks[:top_k]
