"""Broker de eventos em memória + persistência para SSE com replay."""

from __future__ import annotations

import asyncio
from typing import Any

from app.db import Database


class EventBroker:
    def __init__(self, db: Database) -> None:
        self.db = db
        self._loop: asyncio.AbstractEventLoop | None = None
        self._subs: dict[int, set[asyncio.Queue]] = {}

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(
        self,
        job_id: int,
        event_type: str,
        payload: dict[str, Any],
        *,
        item_id: int | None = None,
    ) -> dict[str, Any]:
        event = self.db.add_event(job_id, event_type, payload, item_id=item_id)
        self._dispatch(event)
        return event

    def _dispatch(self, event: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        for queue in list(self._subs.get(event["job_id"], ())):
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except RuntimeError:
                pass

    def subscribe(self, job_id: int) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subs.setdefault(job_id, set()).add(queue)
        return queue

    def unsubscribe(self, job_id: int, queue: asyncio.Queue) -> None:
        subs = self._subs.get(job_id)
        if subs:
            subs.discard(queue)
            if not subs:
                self._subs.pop(job_id, None)
