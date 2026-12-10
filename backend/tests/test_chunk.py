from __future__ import annotations

import pytest

from app.ingestion.chunk import ChunkingError, chunk_pages
from app.ingestion.extract import ExtractedPage


def test_chunks_respect_token_limits() -> None:
    pages = [ExtractedPage(page=1, text="alpha " * 2000, section="Page 1")]

    chunks = chunk_pages(pages, chunk_tokens=500, overlap_tokens=100)

    assert len(chunks) >= 4
    assert all(chunk.token_count <= 500 for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.page == 1 for chunk in chunks)


def test_chunks_keep_page_numbers() -> None:
    pages = [
        ExtractedPage(page=1, text="short page", section="Page 1"),
        ExtractedPage(page=2, text="beta " * 900, section="Page 2"),
    ]

    chunks = chunk_pages(pages, chunk_tokens=300, overlap_tokens=60)

    assert {chunk.page for chunk in chunks} == {1, 2}
    assert chunks[0].text == "short page"
    assert all(chunk.token_count <= 300 for chunk in chunks)


def test_short_text_produces_one_chunk() -> None:
    chunks = chunk_pages(
        [ExtractedPage(page=1, text="one short sentence", section="Document")],
        chunk_tokens=500,
        overlap_tokens=50,
    )

    assert len(chunks) == 1
    assert chunks[0].token_count > 0


def test_chunk_settings_are_validated() -> None:
    pages = [ExtractedPage(page=1, text="some text")]

    with pytest.raises(ChunkingError):
        chunk_pages(pages, chunk_tokens=49, overlap_tokens=10)

    with pytest.raises(ChunkingError):
        chunk_pages(pages, chunk_tokens=100, overlap_tokens=100)


def test_empty_pages_are_rejected() -> None:
    with pytest.raises(ChunkingError):
        chunk_pages([ExtractedPage(page=1, text="   ")], chunk_tokens=100, overlap_tokens=10)
