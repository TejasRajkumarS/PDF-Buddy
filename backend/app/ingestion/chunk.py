from __future__ import annotations

from dataclasses import dataclass

import tiktoken

from .extract import ExtractedPage


class ChunkingError(Exception):
    pass


@dataclass
class TextChunk:
    page: int
    section: str
    index: int
    text: str
    token_count: int


def _get_encoding():
    return tiktoken.get_encoding("cl100k_base")


def chunk_pages(
    pages: list[ExtractedPage], chunk_tokens: int = 700, overlap_tokens: int = 105
) -> list[TextChunk]:
    if chunk_tokens < 50:
        raise ChunkingError("Chunk size is too small.")
    if overlap_tokens >= chunk_tokens:
        raise ChunkingError("Chunk overlap must be smaller than the chunk size.")

    encoding = _get_encoding()
    step = max(1, chunk_tokens - overlap_tokens)
    chunks: list[TextChunk] = []

    for page in pages:
        token_ids = encoding.encode(page.text)
        start = 0
        while start < len(token_ids):
            end = min(start + chunk_tokens, len(token_ids))
            text = encoding.decode(token_ids[start:end]).strip()
            if text:
                chunks.append(
                    TextChunk(
                        page=page.page,
                        section=page.section,
                        index=len(chunks),
                        text=text,
                        token_count=end - start,
                    )
                )
            if end >= len(token_ids):
                break
            start += step

    if not chunks:
        raise ChunkingError("No text chunks were produced.")
    return chunks
