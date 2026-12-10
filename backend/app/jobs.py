from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from .db import SessionLocal
from .ingestion.pipeline import process_document
from .models import Document

logger = logging.getLogger(__name__)


class IngestionWorker:
    def __init__(self) -> None:
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="ingestion-worker")

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    def enqueue(self, doc_id: str) -> None:
        self.queue.put_nowait(doc_id)

    async def _run(self) -> None:
        while True:
            doc_id = await self.queue.get()
            try:
                await asyncio.to_thread(process_document, doc_id)
            except Exception:  # noqa: BLE001 - keep the worker alive
                logger.exception("Ingestion worker crashed for %s", doc_id)
            finally:
                self.queue.task_done()

    @property
    def pending(self) -> int:
        return self.queue.qsize()


worker = IngestionWorker()


def requeue_pending() -> None:
    with SessionLocal() as db:
        documents = list(
            db.scalars(select(Document).where(Document.status.in_(["queued", "processing"]))).all()
        )
        for document in documents:
            document.status = "queued"
            document.progress = 0.0
            document.error = None
            db.add(document)
        db.commit()

        for document in documents:
            worker.enqueue(document.id)

    if documents:
        logger.info("Requeued %d unfinished document(s)", len(documents))
