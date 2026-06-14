"""Deterministic fake embeddings — same text always yields the same unit vector, so semantic
search tests are repeatable without a model or key.
"""

from __future__ import annotations

import hashlib
import math

from .base import EmbeddingClient


class FakeEmbeddingClient(EmbeddingClient):
    def __init__(self, dim: int = 1536) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def _vec(self, text: str) -> list[float]:
        out: list[float] = []
        block = 0
        while len(out) < self._dim:
            digest = hashlib.sha256(f"{text}:{block}".encode()).digest()
            for j in range(0, len(digest), 4):
                out.append(int.from_bytes(digest[j : j + 4], "big") / 2**32 * 2 - 1)
                if len(out) >= self._dim:
                    break
            block += 1
        norm = math.sqrt(sum(x * x for x in out)) or 1.0
        return [x / norm for x in out]
