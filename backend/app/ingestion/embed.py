from __future__ import annotations

import time
from collections.abc import Callable

from ..config import settings
from ..db import SessionLocal
from ..settings_store import get_api_key, get_effective


class EmbeddingError(Exception):
    pass


BATCH_SIZE = 50


def _is_auth_error(message: str) -> bool:
    lowered = message.lower()
    return any(
        marker in lowered
        for marker in (
            "api key",
            "api_key",
            "unauthorized",
            "401",
            "403",
            "permission",
            "authentication",
            "invalid_api_key",
            "incorrect api key",
        )
    )


def _resolve_embedding_config(
    api_key: str | None = None,
    model: str | None = None,
    dim: int | None = None,
) -> tuple[str | None, str, int]:
    """Fill any missing key/model/dim from the saved Settings.

    Callers that already hold a database session (ingestion pipeline, chat
    router) pass all three explicitly. There is no .env key fallback.
    """
    if api_key and model and dim:
        return api_key, model, dim
    try:
        with SessionLocal() as db:
            effective = get_effective(db)
            return (
                api_key or get_api_key(db),
                model or str(effective["embedding_model"]),
                dim or int(effective["embedding_dim"]),
            )
    except Exception:  # noqa: BLE001 - fall back to built-in defaults if the lookup fails
        return (
            api_key,
            model or settings.embedding_model,
            dim or settings.embedding_dim,
        )


def _embedding_kwargs(
    model: str, batch: list[str], task_type: str, dim: int, resolved_key: str
) -> dict:
    kwargs: dict = {
        "model": model,
        "input": batch,
        "api_key": resolved_key,
    }
    # task_type and dimensions are only understood by some providers.
    # Sending them to the others can fail the request, so scope them.
    if model.startswith("gemini/"):
        kwargs["task_type"] = task_type
        kwargs["dimensions"] = dim
    elif model.startswith(("openai/", "openrouter/")):
        kwargs["dimensions"] = dim
    # NVIDIA NIM embedding models use their native dimension and take
    # neither argument, so nothing extra is sent for "nvidia_nim/...".
    return kwargs


def _embed_batch(
    batch: list[str],
    task_type: str,
    api_key: str | None = None,
    model: str | None = None,
    dim: int | None = None,
) -> list[list[float]]:
    resolved_key, resolved_model, resolved_dim = _resolve_embedding_config(api_key, model, dim)
    if not resolved_key:
        raise EmbeddingError(
            "No API key is configured. Add your own provider key in Settings and retry."
        )

    last_error: Exception | None = None
    for attempt in range(5):
        try:
            import litellm

            response = litellm.embedding(
                **_embedding_kwargs(resolved_model, batch, task_type, resolved_dim, resolved_key)
            )
            items = sorted(response.data, key=lambda item: item["index"])
            vectors = [list(item["embedding"]) for item in items]
            for vector in vectors:
                if len(vector) != resolved_dim:
                    raise EmbeddingError(
                        f"Embedding returned {len(vector)} dimensions, expected "
                        f"{resolved_dim}. Check the embedding model and dimension in Settings."
                    )
            return vectors
        except EmbeddingError:
            raise
        except Exception as exc:  # noqa: BLE001 - provider errors are varied
            last_error = exc
            message = str(exc)
            if _is_auth_error(message):
                raise EmbeddingError(f"The AI provider rejected the API key: {message}") from exc
            if attempt == 4:
                break
            time.sleep(min(20, 2**attempt))
    raise EmbeddingError(f"Embedding request failed: {last_error}")


def embed_texts(
    texts: list[str],
    progress: Callable[[int, int], None] | None = None,
    task_type: str = "RETRIEVAL_DOCUMENT",
    api_key: str | None = None,
    model: str | None = None,
    dim: int | None = None,
) -> list[list[float]]:
    resolved_key, resolved_model, resolved_dim = _resolve_embedding_config(api_key, model, dim)
    vectors: list[list[float]] = []
    total = len(texts)
    for start in range(0, total, BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        vectors.extend(
            _embed_batch(batch, task_type, resolved_key, resolved_model, resolved_dim)
        )
        if progress is not None:
            progress(len(vectors), total)
    if len(vectors) != total:
        raise EmbeddingError("Embedding provider returned an unexpected number of vectors.")
    return vectors


def embed_query(
    text: str,
    api_key: str | None = None,
    model: str | None = None,
    dim: int | None = None,
) -> list[float]:
    vectors = embed_texts(
        [text], task_type="RETRIEVAL_QUERY", api_key=api_key, model=model, dim=dim
    )
    return vectors[0]
