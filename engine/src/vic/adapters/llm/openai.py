"""OpenAI LLM client. Structured JSON via Chat Completions ``response_format`` json_schema.

Lazy SDK import, round-robin across keys, returns ``(dict, LLMUsage)``. The OpenAI SDK retries
429/5xx with backoff itself. strict=False keeps it tolerant of optional fields in our schemas
while still steering output to the schema.
"""

from __future__ import annotations

import itertools
import json

from .base import LLMClient, LLMUsage, Tier
from .structured import harden_schema

# Approximate USD per 1M tokens (input, output) — for budgeting, not billing.
_PRICES: dict[str, tuple[float, float]] = {
    "gpt-5.5": (5.0, 30.0),
    "gpt-5.4": (2.5, 15.0),
    "gpt-5.4-mini": (0.2, 1.25),
}


def _cost(model: str, in_tok: int, out_tok: int) -> float:
    in_p, out_p = _PRICES.get(model, (5.0, 30.0))
    return round(in_tok / 1e6 * in_p + out_tok / 1e6 * out_p, 6)


class OpenAILLMClient(LLMClient):
    def __init__(
        self,
        *,
        api_keys: list[str],
        model_smart: str = "gpt-5.5",
        model_fast: str = "gpt-5.4-mini",
    ) -> None:
        from openai import AsyncOpenAI  # lazy

        if not api_keys:
            raise ValueError("at least one OpenAI API key is required")
        self._clients = [AsyncOpenAI(api_key=k) for k in api_keys]
        self._cycle = itertools.cycle(range(len(self._clients)))
        self._models = {"smart": model_smart, "fast": model_fast}

    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        client = self._clients[next(self._cycle)]
        model = self._models[tier]
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "vic_output",
                    "schema": harden_schema(schema),
                    "strict": False,
                },
            },
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        usage = resp.usage
        in_tok = getattr(usage, "prompt_tokens", 0) or 0
        out_tok = getattr(usage, "completion_tokens", 0) or 0
        return data, LLMUsage(in_tok, out_tok, _cost(model, in_tok, out_tok))
