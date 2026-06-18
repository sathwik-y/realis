"""Redis Streams job queue. Producer (Java) XADDs; engine reads via a consumer group + acks.

Wire format: one stream field `body` holding the JSON job envelope (see contracts/jobs/).
Using a consumer group means an un-acked job (engine crash mid-processing) is redeliverable.
"""

from __future__ import annotations

import json

import redis.asyncio as aioredis
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError

from .base import JobQueue, Message


class RedisStreamsJobQueue(JobQueue):
    def __init__(self, url: str, stream: str, group: str, consumer: str) -> None:
        self._r = aioredis.Redis.from_url(url)
        self._stream = stream
        self._group = group
        self._consumer = consumer

    async def ensure(self) -> None:
        try:
            await self._r.xgroup_create(self._stream, self._group, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def publish(self, job: dict) -> str:
        msg_id = await self._r.xadd(self._stream, {"body": json.dumps(job)})
        return msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)

    async def consume(self, block_ms: int, count: int = 10) -> list[Message]:
        try:
            resp = await self._r.xreadgroup(
                self._group,
                self._consumer,
                {self._stream: ">"},
                count=count,
                block=block_ms,
            )
        except RedisTimeoutError:
            # redis-py 8 enforces a read ceiling: a blocking XREADGROUP that elapses
            # with no new entries raises here instead of returning nil. That just means
            # "no messages this poll" -- honor the JobQueue "empty list on timeout"
            # contract so the worker doesn't treat every idle poll as a failure.
            return []
        messages: list[Message] = []
        for _stream, entries in resp or []:
            for msg_id, fields in entries:
                raw = fields.get(b"body") or fields.get("body")
                body = json.loads(raw)
                mid = msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)
                messages.append(Message(id=mid, body=body))
        return messages

    async def ack(self, message_id: str) -> None:
        await self._r.xack(self._stream, self._group, message_id)

    async def close(self) -> None:
        await self._r.aclose()
