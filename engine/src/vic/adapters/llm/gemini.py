"""Gemini LLM client (google-genai). Uses JSON mode with a response schema; converts token
usage to an estimated dollar cost so the Budget governor can charge it.

The google-genai import is lazy so the rest of the engine runs without the package/key when
LLM_PROVIDER=fake.
"""

from __future__ import annotations

import json

from tenacity import retry, stop_after_attempt, wait_exponential

from .base import LLMClient, LLMUsage, Tier

# Approximate USD per 1M tokens (input, output). Estimates for budgeting, not billing.
_PRICES: dict[str, tuple[float, float]] = {
    "gemini-2.5-pro": (1.25, 10.0),
    "gemini-2.5-flash": (0.30, 2.50),
}


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = _PRICES.get(model, (1.0, 5.0))
    return round(input_tokens / 1e6 * in_price + output_tokens / 1e6 * out_price, 6)


class GeminiLLMClient(LLMClient):
    def __init__(self, *, api_key: str, model_smart: str, model_fast: str) -> None:
        from google import genai  # lazy

        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for LLM_PROVIDER=gemini")
        self._client = genai.Client(api_key=api_key)
        self._models = {"smart": model_smart, "fast": model_fast}

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, max=10), reraise=True)
    async def generate_json(
        self, *, system: str, prompt: str, schema: dict, tier: Tier = "smart"
    ) -> tuple[dict, LLMUsage]:
        from google.genai import types  # lazy

        model = self._models[tier]
        resp = await self._client.aio.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        data = json.loads(resp.text)
        usage_md = resp.usage_metadata
        in_tok = getattr(usage_md, "prompt_token_count", 0) or 0
        out_tok = getattr(usage_md, "candidates_token_count", 0) or 0
        return data, LLMUsage(in_tok, out_tok, _estimate_cost(model, in_tok, out_tok))
