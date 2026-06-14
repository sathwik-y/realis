"""The queue worker: consume jobs, dispatch to handlers, ack.

Mental model: the queue is only a *trigger*. Durable state lives in Postgres (e.g. a run's
status). So a handler owns its own failure recording, and the worker acks once the handler
returns — a job is never reprocessed just because it errored after recording its outcome.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from .adapters.jobqueue.base import JobQueue, Message

Handler = Callable[[dict], Awaitable[None]]
_log = logging.getLogger("vic.worker")


class Worker:
    def __init__(self, queue: JobQueue, handlers: dict[str, Handler], block_ms: int = 5000) -> None:
        self._queue = queue
        self._handlers = handlers
        self._block_ms = block_ms
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        await self._queue.ensure()
        _log.info("worker started; handlers=%s", list(self._handlers))
        while not self._stop.is_set():
            try:
                messages = await self._queue.consume(self._block_ms)
            except Exception:
                _log.exception("consume failed; backing off")
                await asyncio.sleep(1)
                continue
            for message in messages:
                await self._dispatch(message)

    async def _dispatch(self, message: Message) -> None:
        job_type = message.body.get("type")
        handler = self._handlers.get(job_type)
        try:
            if handler is None:
                _log.warning("no handler for job type %r; dropping", job_type)
                return
            await handler(message.body.get("payload", {}))
        except Exception:
            _log.exception("handler for %r failed", job_type)
        finally:
            await self._queue.ack(message.id)
