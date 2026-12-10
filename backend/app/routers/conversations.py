from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from ..db import SessionLocal, get_db
from ..ingestion.embed import EmbeddingError
from ..llm.chat import (
    NO_SOURCES_ANSWER,
    ChatUsage,
    build_messages,
    build_title,
    describe_completion_error,
    source_payload,
    stream_completion,
)
from ..models import Collection, Conversation, Document, Message, UsageEvent, new_id, utcnow
from ..retrieval.query import retrieve
from ..schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    MessageCreate,
    MessageOut,
)
from ..settings_store import get_api_key, get_effective

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])

MAX_SCOPE_DOCUMENTS = 200


def _validate_collection(db: Session, collection_id: str | None) -> None:
    if collection_id and db.get(Collection, collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")


def _validate_document_ids(db: Session, document_ids: list[str] | None) -> list[str]:
    if not document_ids:
        return []

    unique = list(dict.fromkeys(document_ids))
    if len(unique) > MAX_SCOPE_DOCUMENTS:
        raise HTTPException(
            status_code=422,
            detail=f"A scope can include at most {MAX_SCOPE_DOCUMENTS} documents.",
        )

    found = set(db.scalars(select(Document.id).where(Document.id.in_(unique))).all())
    missing = [doc_id for doc_id in unique if doc_id not in found]
    if missing:
        raise HTTPException(status_code=404, detail="Some documents in this scope no longer exist.")
    return unique


@router.get("", response_model=list[ConversationOut])
def list_conversations(db: Session = Depends(get_db)) -> list[Conversation]:
    query = select(Conversation).order_by(Conversation.updated_at.desc()).limit(100)
    return list(db.scalars(query).all())


@router.post("", response_model=ConversationOut, status_code=201)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db)) -> Conversation:
    _validate_collection(db, payload.collection_id)
    title = (payload.title or "New chat").strip() or "New chat"
    conversation = Conversation(
        title=title,
        collection_id=payload.collection_id,
        document_ids=_validate_document_ids(db, payload.document_ids),
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, db: Session = Depends(get_db)) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: str, payload: ConversationUpdate, db: Session = Depends(get_db)
) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            raise HTTPException(status_code=422, detail="Title cannot be empty.")
        conversation.title = title

    if "collection_id" in payload.model_fields_set:
        _validate_collection(db, payload.collection_id)
        conversation.collection_id = payload.collection_id

    if payload.document_ids is not None:
        conversation.document_ids = _validate_document_ids(db, payload.document_ids)

    conversation.updated_at = utcnow()
    db.commit()
    db.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)) -> Response:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conversation)
    db.commit()
    return Response(status_code=204)


def _save_assistant_message(
    conversation_id: str,
    message_id: str,
    content: str,
    sources: list[dict],
    model: str | None,
    usage: ChatUsage,
) -> Message:
    with SessionLocal() as write_db:
        message = Message(
            id=message_id,
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            sources=sources,
            model=model,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
        )
        conversation = write_db.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = utcnow()
            write_db.add(conversation)
        write_db.add(message)
        write_db.add(
            UsageEvent(
                kind="chat",
                model=model or "unknown",
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            )
        )
        write_db.commit()
        write_db.refresh(message)
        write_db.expunge(message)
        return message


@router.post("/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: str,
    payload: MessageCreate,
    db: Session = Depends(get_db),
) -> EventSourceResponse:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    question = payload.content.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Message cannot be empty.")
    api_key = get_api_key(db)
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail=(
                "No API key is configured. Add your own provider key in Settings. "
                "No key is read from backend/.env."
            ),
        )

    effective = get_effective(db)
    history_rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(8)
        ).all()
    )
    history = [(row.role, row.content) for row in reversed(history_rows)]

    try:
        chunks = await asyncio.to_thread(
            retrieve,
            question,
            int(effective["retrieval_top_k"]),
            conversation.document_ids or None,
            conversation.collection_id,
            bool(effective["rerank_enabled"]),
            api_key=api_key,
            embedding_model=str(effective["embedding_model"]),
            embedding_dim=int(effective["embedding_dim"]),
        )
    except EmbeddingError as exc:
        logger.warning("Embedding failed: %s", exc)
        raise HTTPException(status_code=502, detail="Could not search your library.") from exc
    except Exception as exc:  # noqa: BLE001 - details stay in server logs
        logger.exception("Retrieval failed")
        raise HTTPException(
            status_code=502, detail="Could not search your library."
        ) from exc

    sources = [source_payload(chunk, index) for index, chunk in enumerate(chunks, start=1)]
    messages_for_model = build_messages(question, chunks, history)
    model = str(effective["chat_model"])

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=question,
        sources=[],
    )
    db.add(user_message)
    if conversation.title == "New chat":
        conversation.title = build_title(question)
    conversation.updated_at = utcnow()
    db.add(conversation)
    db.commit()

    title = conversation.title
    assistant_id = new_id()
    usage = ChatUsage()

    async def event_stream() -> AsyncIterator[dict[str, str]]:
        collected: list[str] = []
        saved = False

        def persist() -> Message:
            nonlocal saved
            content = "".join(collected).strip()
            message = _save_assistant_message(
                conversation.id,
                assistant_id,
                content,
                sources,
                model,
                usage,
            )
            saved = True
            return message

        try:
            yield {
                "event": "sources",
                "data": json.dumps({"sources": sources}, ensure_ascii=False),
            }

            if not chunks:
                collected.append(NO_SOURCES_ANSWER)
                yield {
                    "event": "delta",
                    "data": json.dumps({"text": NO_SOURCES_ANSWER}, ensure_ascii=False),
                }
            else:
                async for piece in stream_completion(
                    model, messages_for_model, api_key, usage
                ):
                    collected.append(piece)
                    yield {
                        "event": "delta",
                        "data": json.dumps({"text": piece}, ensure_ascii=False),
                    }

            message = persist()
            yield {
                "event": "done",
                "data": json.dumps(
                    {
                        "message": MessageOut.model_validate(message).model_dump(mode="json"),
                        "title": title,
                    },
                    ensure_ascii=False,
                ),
            }
        except asyncio.CancelledError:
            if not saved:
                try:
                    persist()
                except Exception:  # noqa: BLE001 - the client is gone
                    logger.exception("Could not persist a cancelled response")
            raise
        except Exception as exc:  # noqa: BLE001 - report provider failures to the client
            logger.exception("Chat completion failed")
            friendly = describe_completion_error(exc)
            if not saved:
                if not collected:
                    collected.append(friendly)
                try:
                    persist()
                except Exception:  # noqa: BLE001 - keep streaming the error
                    logger.exception("Could not persist the failed response")
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "message": friendly,
                    },
                    ensure_ascii=False,
                ),
            }

    return EventSourceResponse(
        event_stream(),
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
