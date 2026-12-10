from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import Select, func, select, text
from sqlalchemy.orm import Session

from ..auth import require_auth
from ..config import settings
from ..db import get_db
from ..models import Conversation, Document
from ..schemas import HealthOut, StatsOut

router = APIRouter(tags=["system"])


def _scalar(db: Session, query: Select) -> int:
    value = db.scalar(query)
    return int(value or 0)


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> HealthOut:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "error"
    return HealthOut(
        status="ok" if database == "ok" else "degraded",
        version=settings.version,
        database=database,
    )


@router.get("/stats", response_model=StatsOut, dependencies=[Depends(require_auth)])
def stats(db: Session = Depends(get_db)) -> StatsOut:
    return StatsOut(
        documents=_scalar(db, select(func.count()).select_from(Document)),
        conversations=_scalar(db, select(func.count()).select_from(Conversation)),
        pages=_scalar(db, select(func.coalesce(func.sum(Document.page_count), 0))),
        chunks=_scalar(db, select(func.coalesce(func.sum(Document.chunk_count), 0))),
        storage_bytes=_scalar(db, select(func.coalesce(func.sum(Document.size_bytes), 0))),
    )
