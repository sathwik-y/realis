"""PING job handler — proves the Java → Redis → Python round trip.

On receipt the engine writes `vic:ping:ack:{nonce}` (60s TTL) which the control plane polls.
"""

from __future__ import annotations

import redis.asyncio as aioredis

from ..config import Settings, get_settings


async def handle_ping(payload: dict, settings: Settings | None = None) -> None:
    s = settings or get_settings()
    nonce = payload.get("nonce", "")
    client = aioredis.Redis.from_url(s.redis_url)
    try:
        await client.set(f"vic:ping:ack:{nonce}", "1", ex=60)
    finally:
        await client.aclose()
