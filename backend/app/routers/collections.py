from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Collection, Conversation, Document, utcnow
from ..schemas import CollectionCreate, CollectionOut, CollectionUpdate

router = APIRouter(prefix="/collections", tags=["collections"])


@router.get("", response_model=list[CollectionOut])
def list_collections(db: Session = Depends(get_db)) -> list[Collection]:
    return list(db.scalars(select(Collection).order_by(Collection.created_at.desc())).all())


@router.post("", response_model=CollectionOut, status_code=201)
def create_collection(payload: CollectionCreate, db: Session = Depends(get_db)) -> Collection:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Collection name cannot be empty.")
    existing = db.scalar(select(Collection).where(func.lower(Collection.name) == name.lower()))
    if existing is not None:
        raise HTTPException(status_code=409, detail="A collection with that name already exists.")
    collection = Collection(name=name, description=payload.description)
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return collection


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str, payload: CollectionUpdate, db: Session = Depends(get_db)
) -> Collection:
    collection = db.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="Collection name cannot be empty.")
        existing = db.scalar(
            select(Collection).where(
                func.lower(Collection.name) == name.lower(), Collection.id != collection_id
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=409, detail="A collection with that name already exists."
            )
        collection.name = name

    if "description" in payload.model_fields_set:
        collection.description = payload.description

    db.commit()
    db.refresh(collection)
    return collection


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: str, db: Session = Depends(get_db)) -> Response:
    collection = db.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")

    document_ids = list(
        db.scalars(select(Document.id).where(Document.collection_id == collection_id)).all()
    )
    for conversation in db.scalars(
        select(Conversation).where(Conversation.collection_id == collection_id)
    ).all():
        conversation.collection_id = None
        conversation.document_ids = document_ids
        conversation.updated_at = utcnow()

    db.delete(collection)
    db.commit()
    return Response(status_code=204)
