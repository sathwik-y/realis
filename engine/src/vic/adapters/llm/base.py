"""LLM interface. Everything goes through `generate_json` with a JSON schema, so call sites get
validated structured output and the implementation can enforce it. A run's Budget charges the
returned `cost_usd`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

Tier = Literal["smart", "fast"]


@dataclass
class LLMUsage:
    input_tokens: int
    output_tokens: int
    cost_usd: float


class LLMClient(ABC):
    @abstractmethod
    async def generate_json(
        self,
        *,
        system: str,
        prompt: str,
        schema: dict,
        tier: Tier = "smart",
    ) -> tuple[dict, LLMUsage]:
        """Return (parsed_json, usage). The implementation guarantees `parsed_json` conforms to
        `schema` (model JSON mode + retry), so callers never parse free text."""
