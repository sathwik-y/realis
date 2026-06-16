"""Rotation pool over several LLM clients — one per active user key. Each `generate_json`
round-robins to the next client (spreading free-tier limits across keys and providers) and, if
that client raises after its own internal retries, fails over to the next one in the pool.
"""

from __future__ import annotations

import itertools

from .base import LLMClient, LLMUsage, Tier


class PooledLLMClient(LLMClient):
    def __init__(self, clients: list[LLMClient]) -> None:
        if not clients:
            raise ValueError("at least one client is required for the pool")
        self._clients = clients
        self._cycle = itertools.cycle(range(len(clients)))

    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        last_exc: Exception | None = None
        # Try each client at most once per call; the cycle keeps advancing so the next call
        # starts where this one left off.
        for _ in range(len(self._clients)):
            client = self._clients[next(self._cycle)]
            try:
                return await client.generate_json(
                    system=system, prompt=prompt, schema=schema, tier=tier
                )
            except Exception as e:  # noqa: BLE001 — fail over to the next key/provider
                last_exc = e
        assert last_exc is not None
        raise last_exc
