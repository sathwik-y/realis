"""Gemini LLM client with key rotation. Round-robins across keys and, on a rate-limit/quota
error, retries on the next key — so multiple free-tier keys raise the effective throughput.

google-genai is imported lazily so the engine runs without it when LLM_PROVIDER=fake.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import re

from .base import LLMClient, LLMUsage, Tier

_RETRY_RE = re.compile(r"retry in ([\d.]+)s", re.IGNORECASE)

# Approximate USD per 1M tokens (input, output). Estimates for budgeting, not billing.
_PRICES: dict[str, tuple[float, float]] = {
    "gemini-2.5-pro": (1.25, 10.0),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.0-flash": (0.10, 0.40),
}
# Errors worth retrying on another key / after a backoff: rate limits AND transient server
# errors (503 overloaded / 500 internal), which are common on the free tier. Genuine client
# errors (400 bad request, invalid key, 404 unknown model) are NOT here, so they fail fast.
_RETRYABLE_MARKERS = (
    "rate", "quota", "exhaust", "429", "resource_exhausted",
    "unavailable", "overloaded", "try again", "high demand", "503", "500", "internal",
)


def _is_retryable(message: str) -> bool:
    msg = message.lower()
    return any(marker in msg for marker in _RETRYABLE_MARKERS)


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = _PRICES.get(model, (1.0, 5.0))
    return round(input_tokens / 1e6 * in_price + output_tokens / 1e6 * out_price, 6)


class GeminiLLMClient(LLMClient):
    def __init__(self, *, api_keys: list[str], model_smart: str, model_fast: str) -> None:
        from google import genai  # lazy

        if not api_keys:
            raise ValueError("at least one Gemini API key is required")
        self._clients = [genai.Client(api_key=k) for k in api_keys]
        self._cycle = itertools.cycle(range(len(self._clients)))
        self._models = {"smart": model_smart, "fast": model_fast}

    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        from google.genai import types  # lazy

        model = self._models[tier]
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
        )
        # Enough attempts to rotate every key several times and ride out a transient spike.
        max_attempts = 3 * len(self._clients) + 6
        for attempt in range(1, max_attempts + 1):
            client = self._clients[next(self._cycle)]
            try:
                resp = await client.aio.models.generate_content(
                    model=model, contents=prompt, config=config
                )
                data = json.loads(resp.text)
                meta = resp.usage_metadata
                in_tok = getattr(meta, "prompt_token_count", 0) or 0
                out_tok = getattr(meta, "candidates_token_count", 0) or 0
                return data, LLMUsage(in_tok, out_tok, _estimate_cost(model, in_tok, out_tok))
            except Exception as e:  # noqa: BLE001
                if not _is_retryable(str(e)) or attempt == max_attempts:
                    raise
                if attempt % len(self._clients) == 0:  # cycled all keys → back off
                    match = _RETRY_RE.search(str(e))
                    await asyncio.sleep(min((float(match.group(1)) + 1) if match else 12.0, 30.0))
        raise RuntimeError("unreachable")
