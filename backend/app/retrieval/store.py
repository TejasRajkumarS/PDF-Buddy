from __future__ import annotations

import logging
from datetime import UTC, datetime

import lancedb
import pyarrow as pa

from ..config import settings
from ..ingestion.chunk import TextChunk

logger = logging.getLogger(__name__)

TABLE_NAME = "chunks"


def _chunk_schema(embedding_dim: int) -> pa.Schema:
    return pa.schema(
        [
            pa.field("id", pa.string(), nullable=False),
            pa.field("doc_id", pa.string(), nullable=False),
            pa.field("collection_id", pa.string(), nullable=True),
            pa.field("filename", pa.string(), nullable=False),
            pa.field("page", pa.int32(), nullable=False),
            pa.field("section", pa.string(), nullable=False),
            pa.field("chunk_index", pa.int32(), nullable=False),
            pa.field("text", pa.string(), nullable=False),
            pa.field("ingested_at", pa.string(), nullable=False),
            pa.field("vector", pa.list_(pa.float32(), embedding_dim), nullable=False),
        ]
    )


def connect():
    settings.lancedb_dir.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(settings.lancedb_dir))


def _schema_dim(table) -> int | None:
    try:
        vector_type = table.schema.field("vector").type
    except Exception:  # noqa: BLE001 - schema introspection is best effort
        return None
    size = getattr(vector_type, "list_size", None)
    return int(size) if size is not None else None


def ensure_table(embedding_dim: int | None = None):
    """Open the chunks table, creating it at the requested dimension.

    When a dimension is passed explicitly (ingestion and retrieval, from
    Settings) and the existing table was built at another dimension, its
    vectors are incompatible with the new embedding model, so the table is
    recreated empty. Documents then need reprocessing to repopulate it.
    With no dimension (delete/count helpers) the existing table is used as is.
    """
    dim = embedding_dim or settings.embedding_dim
    database = connect()
    if TABLE_NAME in database.table_names():
        table = database.open_table(TABLE_NAME)
        if embedding_dim is not None and _schema_dim(table) not in (None, dim):
            logger.info(
                "Embedding dimension changed from %s to %s. Recreating the chunk index.",
                _schema_dim(table),
                dim,
            )
            try:
                database.drop_table(TABLE_NAME)
            except Exception:  # noqa: BLE001 - keep the old table if the drop fails
                logger.exception("Could not drop the incompatible chunk table")
                return table
            return database.create_table(TABLE_NAME, schema=_chunk_schema(dim))
        return table
    return database.create_table(TABLE_NAME, schema=_chunk_schema(dim))


def _document_filter(doc_id: str) -> str:
    # Strip quotes: LanceDB/DataFusion doesn't treat \' as an escape, so an
    # unescaped quote here would break the delete filter.
    safe = doc_id.replace("'", "")
    return f"doc_id = '{safe}'"


def add_document_chunks(
    doc_id: str,
    filename: str,
    collection_id: str | None,
    chunks: list[TextChunk],
    vectors: list[list[float]],
    embedding_dim: int | None = None,
) -> None:
    if len(chunks) != len(vectors):
        raise ValueError("Chunk and vector counts do not match.")
    if not chunks:
        return

    table = ensure_table(embedding_dim)
    now = datetime.now(UTC).isoformat()
    rows = [
        {
            "id": f"{doc_id}:{chunk.index}",
            "doc_id": doc_id,
            "collection_id": collection_id or "",
            "filename": filename,
            "page": chunk.page,
            "section": chunk.section,
            "chunk_index": chunk.index,
            "text": chunk.text,
            "ingested_at": now,
            "vector": vector,
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    table.add(rows)

    try:
        table.create_fts_index("text", replace=True)
    except Exception:  # noqa: BLE001 - full-text search is an enhancement
        logger.warning("Could not rebuild the full-text index", exc_info=True)


def delete_document_chunks(doc_id: str) -> None:
    try:
        table = ensure_table()
        table.delete(_document_filter(doc_id))
        if table.count_rows() > 0:
            table.create_fts_index("text", replace=True)
    except Exception:  # noqa: BLE001 - deleting metadata must still succeed
        logger.warning("Could not remove chunks for %s", doc_id, exc_info=True)


def chunk_count() -> int:
    try:
        return ensure_table().count_rows()
    except Exception:
        return 0
