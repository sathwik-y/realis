"""Deterministic fake LLM — backs every test so CI is offline, free, and repeatable.

Provide a `handler(system, prompt, schema, tier) -> dict`, or a list of canned responses
returned in order. Records every call on `.calls` for assertions.
"""

from __future__ import annotations

from collections.abc import Callable

from .base import LLMClient, LLMUsage, Tier

Handler = Callable[[str, str, dict, str], dict]


class FakeLLMClient(LLMClient):
    def __init__(
        self,
        *,
        handler: Handler | None = None,
        responses: list[dict] | None = None,
        cost_per_call: float = 0.001,
    ) -> None:
        self._handler = handler
        self._responses = list(responses or [])
        self._cost = cost_per_call
        self.calls: list[dict] = []

    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        self.calls.append({"system": system, "prompt": prompt, "schema": schema, "tier": tier})
        if self._handler is not None:
            result = self._handler(system, prompt, schema, tier)
        elif self._responses:
            result = self._responses.pop(0)
        else:
            raise RuntimeError("FakeLLMClient has no handler and no remaining scripted responses")
        usage = LLMUsage(
            input_tokens=max(1, len(prompt) // 4),
            output_tokens=max(1, len(str(result)) // 4),
            cost_usd=self._cost,
        )
        return result, usage
