from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import SettingsOut, SettingsUpdate
from ..settings_store import get_effective, update_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)) -> SettingsOut:
    return SettingsOut(**get_effective(db))


@router.put("", response_model=SettingsOut)
def write_settings(payload: SettingsUpdate, db: Session = Depends(get_db)) -> SettingsOut:
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    effective = get_effective(db)
    chunk_tokens = int(updates.get("chunk_tokens", effective["chunk_tokens"]))
    chunk_overlap = int(updates.get("chunk_overlap", effective["chunk_overlap"]))
    if chunk_overlap >= chunk_tokens:
        raise HTTPException(
            status_code=422,
            detail="Chunk overlap must be smaller than the chunk size.",
        )
    return SettingsOut(**update_settings(db, updates))
