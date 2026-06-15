"""Anthropic (Claude) LLM client. Structured JSON via the Messages API ``output_config.format``.

google-genai-style: lazy SDK import, round-robin across keys, returns ``(dict, LLMUsage)``. The
Anthropic SDK retries 429/5xx with backoff itself, so no custom retry here.
"""

from __future__ import annotations

import itertools
import json

from .base import LLMClient, LLMUsage, Tier
from .structured import harden_schema

# Approximate USD per 1M tokens (input, output) — for budgeting, not billing.
_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}


def _cost(model: str, in_tok: int, out_tok: int) -> float:
    in_p, out_p = _PRICES.get(model, (5.0, 25.0))
    return round(in_tok / 1e6 * in_p + out_tok / 1e6 * out_p, 6)


class AnthropicLLMClient(LLMClient):
    def __init__(
        self,
        *,
        api_keys: list[str],
        model_smart: str = "claude-opus-4-8",
        model_fast: str = "claude-haiku-4-5",
        max_tokens: int = 8192,
    ) -> None:
        from anthropic import AsyncAnthropic  # lazy

        if not api_keys:
            raise ValueError("at least one Anthropic API key is required")
        self._clients = [AsyncAnthropic(api_key=k) for k in api_keys]
        self._cycle = itertools.cycle(range(len(self._clients)))
        self._models = {"smart": model_smart, "fast": model_fast}
        self._max_tokens = max_tokens

    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        client = self._clients[next(self._cycle)]
        model = self._models[tier]
        resp = await client.messages.create(
            model=model,
            max_tokens=self._max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"format": {"type": "json_schema", "schema": harden_schema(schema)}},
        )
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "{}")
        data = json.loads(text or "{}")
        in_tok = resp.usage.input_tokens or 0
        out_tok = resp.usage.output_tokens or 0
        return data, LLMUsage(in_tok, out_tok, _cost(model, in_tok, out_tok))
