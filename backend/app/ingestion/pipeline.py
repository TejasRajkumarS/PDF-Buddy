from __future__ import annotations

import logging

from ..config import settings
from ..db import SessionLocal
from ..models import Document
from ..retrieval.store import add_document_chunks, delete_document_chunks
from ..settings_store import get_api_key, get_effective
from .chunk import chunk_pages
from .embed import EmbeddingError, embed_texts
from .extract import ExtractionError, extract_document

logger = logging.getLogger(__name__)


def process_document(doc_id: str) -> None:
    with SessionLocal() as db:
        document = db.get(Document, doc_id)
        if document is None:
            return

        document.status = "processing"
        document.progress = 0.01
        document.pages_processed = 0
        document.error = None
        db.commit()

        path = settings.uploads_dir / document.stored_name

        try:
            if not path.exists():
                raise ExtractionError("The uploaded file is missing from disk.")

            effective = get_effective(db)
            pages = extract_document(path, document.mime_type)
            document.page_count = len(pages)
            document.pages_processed = len(pages)
            document.progress = 0.08
            db.commit()

            chunks = chunk_pages(
                pages,
                chunk_tokens=int(effective["chunk_tokens"]),
                overlap_tokens=int(effective["chunk_overlap"]),
            )
            document.chunk_count = len(chunks)
            document.progress = 0.12
            db.commit()

            def on_embed_progress(done: int, total: int) -> None:
                document.progress = 0.12 + 0.78 * (done / total if total else 1.0)
                db.commit()

            vectors = embed_texts(
                [chunk.text for chunk in chunks],
                on_embed_progress,
                api_key=get_api_key(db),
                model=str(effective["embedding_model"]),
                dim=int(effective["embedding_dim"]),
            )
            document.progress = 0.94
            db.commit()

            add_document_chunks(
                doc_id=document.id,
                filename=document.filename,
                collection_id=document.collection_id,
                chunks=chunks,
                vectors=vectors,
                embedding_dim=int(effective["embedding_dim"]),
            )

            document.status = "ready"
            document.progress = 1.0
            db.commit()
            logger.info("Indexed %s (%d chunks)", document.filename, len(chunks))
        except Exception as exc:  # noqa: BLE001 - report the failure to the user
            logger.exception("Ingestion failed for %s", document.filename)
            delete_document_chunks(doc_id)
            document.status = "failed"
            # Crafted errors are user-facing; anything else stays in the logs.
            document.error = (
                str(exc)[:500]
                if isinstance(exc, (ExtractionError, EmbeddingError))
                else "Ingestion failed. Check the server logs for details."
            )
            db.commit()
