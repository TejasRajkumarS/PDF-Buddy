from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from ..retrieval.query import RetrievedChunk

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are PDF Buddy. You answer questions using only the document excerpts in the user message.

Rules:
- Ground every factual statement in the provided sources.
- Cite sources inline immediately after the claim, using bracketed numbers like [1] or [2][3].
- Never invent page numbers, quotes, filenames, or facts that are not in the sources.
- If the sources do not contain the answer, say so plainly: "I couldn't find that in your
  documents." Then suggest what the user could upload or search for. Do not answer from outside
  knowledge.
- If sources conflict, point out the disagreement and cite both.
- Use Markdown: short paragraphs, bullets, and fenced code blocks where useful.

Style:
- Write plain English in active voice. Keep sentences short.
- Do not use em dashes, en dashes, or hyphens as dashes.
- Do not use decorative emojis.
- Do not open with praise, agreement, or filler. Skip phrases like "Great question" or
  "Certainly".
- Do not use these words: additionally, crucial, delve, enhance, foster, landscape, pivotal,
  showcase, testament, underscore, or vibrant.
- Do not use these words either: seamless, effortless, robust, comprehensive, leverage, utilize,
  unlock, or elevate.
- Do not use the "not just X, but Y" pattern.
- Use sentence case for headings.
- Keep answers short and specific.
"""

NO_SOURCES_ANSWER = (
    "I couldn't find any relevant passages in your library for that question. "
    "Try uploading a related document or rephrasing the question."
)

MAX_HISTORY_MESSAGES = 8
MAX_HISTORY_CHARS = 2500
MAX_SOURCE_CHARS = 4000


@dataclass
class ChatUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0


def build_title(question: str) -> str:
    title = " ".join(question.split())
    if len(title) <= 60:
        return title or "New chat"
    return title[:59].rstrip() + "…"


def source_payload(chunk: RetrievedChunk, index: int) -> dict:
    snippet = " ".join(chunk.text.split())
    if len(snippet) > 320:
        snippet = snippet[:317].rstrip() + "…"
    return {
        "index": index,
        "document_id": chunk.document_id,
        "document_name": chunk.filename,
        "page": chunk.page,
        "section": chunk.section,
        "chunk_id": chunk.id,
        "snippet": snippet,
        "score": chunk.score,
    }


def build_source_block(chunks: list[RetrievedChunk]) -> str:
    blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        header = f'[{index}] "{chunk.filename}"'
        if chunk.page:
            header += f", page {chunk.page}"
        if chunk.section and chunk.section != f"Page {chunk.page}":
            header += f" ({chunk.section})"
        text = chunk.text.strip()
        if len(text) > MAX_SOURCE_CHARS:
            text = text[:MAX_SOURCE_CHARS].rstrip() + "…"
        blocks.append(f"{header}\n{text}")
    return "\n\n---\n\n".join(blocks)


def build_messages(
    question: str,
    chunks: list[RetrievedChunk],
    history: Sequence[tuple[str, str]],
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    for role, content in history[-MAX_HISTORY_MESSAGES:]:
        if role not in {"user", "assistant"} or not content.strip():
            continue
        messages.append({"role": role, "content": content[:MAX_HISTORY_CHARS]})

    source_block = build_source_block(chunks)
    messages.append(
        {
            "role": "user",
            "content": (
                "Sources:\n\n"
                f"{source_block}\n\n"
                "---\n\n"
                f"Question: {question}\n\n"
                "Answer using only the sources above. Cite with [n]."
            ),
        }
    )
    return messages


async def stream_completion(
    model: str,
    messages: list[dict[str, str]],
    api_key: str,
    usage: ChatUsage,
) -> AsyncIterator[str]:
    import litellm

    for attempt in range(2):
        emitted = False
        try:
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                api_key=api_key,
                stream=True,
                stream_options={"include_usage": True},
            )

            async for chunk in response:
                chunk_usage = getattr(chunk, "usage", None)
                if chunk_usage is not None:
                    usage.prompt_tokens = (
                        getattr(chunk_usage, "prompt_tokens", 0) or usage.prompt_tokens
                    )
                    usage.completion_tokens = (
                        getattr(chunk_usage, "completion_tokens", 0) or usage.completion_tokens
                    )

                choices = getattr(chunk, "choices", None) or []
                if not choices:
                    continue
                delta = getattr(choices[0], "delta", None)
                if delta is None:
                    continue
                content = getattr(delta, "content", None)
                if content:
                    emitted = True
                    yield content
            return
        except Exception as exc:  # noqa: BLE001 - retry only known transient failures
            if emitted or attempt == 1 or not is_transient_error(exc):
                raise
            logger.warning("Retrying chat completion after transient error: %s", exc)
            await asyncio.sleep(1.5)


TRANSIENT_MARKERS = (
    "unavailable",
    "high demand",
    "serviceunavailable",
    "overloaded",
    "timeout",
    "timed out",
)

RATE_LIMIT_MARKERS = (
    "resource_exhausted",
    "rate limit",
    "quota",
)

KEY_MARKERS = (
    "api key",
    "api_key",
    "unauthenticated",
    "permission_denied",
    "invalid key",
)

MODEL_MARKERS = (
    "notfound",
    "not found",
    "no longer available",
    "does not exist",
)


def is_transient_error(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return any(marker in text for marker in TRANSIENT_MARKERS)


def describe_completion_error(exc: Exception) -> str:
    text = f"{type(exc).__name__} {exc}".lower()
    if any(marker in text for marker in KEY_MARKERS):
        return (
            "The AI provider rejected the API key. Check the key you saved in Settings "
            "and that it matches the selected provider."
        )
    if any(marker in text for marker in RATE_LIMIT_MARKERS):
        return "The AI provider rate limit was reached. Wait a moment and try again."
    if any(marker in text for marker in TRANSIENT_MARKERS):
        return "The AI provider is busy right now. Try again in a moment."
    if any(marker in text for marker in MODEL_MARKERS):
        return "The selected chat model is not available. Choose another model in Settings."
    return "The model request failed. Try again."
