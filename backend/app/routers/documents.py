from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..jobs import worker
from ..models import Collection, Conversation, Document, utcnow
from ..retrieval.store import delete_document_chunks
from ..schemas import DocumentOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
    ".md": "text/markdown",
}

CHUNK_SIZE = 1024 * 1024


def _clean_filename(name: str | None) -> str:
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    if base in {"", ".", ".."}:
        return "document"
    return base[:255]


def _document_path(document: Document) -> Path:
    root = settings.uploads_dir.resolve()
    path = (root / document.stored_name).resolve()
    if root not in path.parents:
        raise HTTPException(status_code=404, detail="Document not found.")
    return path


def _validate_magic(path: Path, suffix: str) -> None:
    with path.open("rb") as handle:
        prefix = handle.read(8)
    if suffix == ".pdf" and not prefix.startswith(b"%PDF"):
        raise HTTPException(status_code=415, detail="That file is not a valid PDF.")
    if suffix in {".docx", ".xlsx"} and not prefix.startswith(b"PK"):
        raise HTTPException(status_code=415, detail="That file is not a valid Office document.")


@router.get("", response_model=list[DocumentOut])
def list_documents(
    collection_id: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[Document]:
    query = select(Document).order_by(Document.created_at.desc())
    if collection_id:
        query = query.where(Document.collection_id == collection_id)
    if status:
        query = query.where(Document.status == status)
    return list(db.scalars(query).all())


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db)) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    collection_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> Document:
    original_name = _clean_filename(file.filename)
    suffix = Path(original_name).suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Supported files: PDF, DOCX, XLSX, TXT, and MD.",
        )
    if collection_id and db.get(Collection, collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    settings.ensure_dirs()
    stored_name = f"{uuid4().hex}{suffix}"
    destination = settings.uploads_dir / stored_name
    digest = hashlib.sha256()
    total = 0
    limit = settings.max_upload_mb * 1024 * 1024

    try:
        with destination.open("wb") as output:
            while chunk := await file.read(CHUNK_SIZE):
                total += len(chunk)
                if total > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Files are limited to {settings.max_upload_mb} MB.",
                    )
                digest.update(chunk)
                output.write(chunk)
        if total == 0:
            raise HTTPException(status_code=422, detail="The uploaded file is empty.")
        _validate_magic(destination, suffix)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    sha256 = digest.hexdigest()
    existing = db.scalar(select(Document).where(Document.sha256 == sha256))
    if existing is not None:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=409,
            detail=f'"{existing.filename}" is already in your library.',
        )

    document = Document(
        filename=original_name,
        stored_name=stored_name,
        mime_type=ALLOWED_TYPES[suffix],
        size_bytes=total,
        sha256=sha256,
        collection_id=collection_id or None,
        status="queued",
        progress=0.0,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    worker.enqueue(document.id)
    return document


@router.get("/{document_id}/file")
def get_document_file(
    document_id: str, download: bool = False, db: Session = Depends(get_db)
) -> FileResponse:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = _document_path(document)
    if not path.exists():
        raise HTTPException(status_code=404, detail="The document file is missing from disk.")
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.filename,
        content_disposition_type="attachment" if download else "inline",
        headers={
            "Cache-Control": "private, no-store",
            # User uploads render sandboxed even when opened directly.
            "Content-Security-Policy": "sandbox",
        },
    )


@router.post("/{document_id}/reprocess", response_model=DocumentOut, status_code=202)
def reprocess_document(document_id: str, db: Session = Depends(get_db)) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if document.status in {"queued", "processing"}:
        raise HTTPException(status_code=409, detail="This document is already being processed.")

    delete_document_chunks(document.id)
    document.status = "queued"
    document.progress = 0.0
    document.pages_processed = 0
    document.page_count = 0
    document.chunk_count = 0
    document.error = None
    db.commit()
    db.refresh(document)
    worker.enqueue(document.id)
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> Response:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    delete_document_chunks(document.id)
    _document_path(document).unlink(missing_ok=True)

    for conversation in db.scalars(select(Conversation)).all():
        ids = conversation.document_ids or []
        if document_id in ids:
            conversation.document_ids = [item for item in ids if item != document_id]
            conversation.updated_at = utcnow()

    db.delete(document)
    db.commit()
    return Response(status_code=204)
