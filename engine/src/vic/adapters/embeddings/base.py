"""Embedding interface for the public-findings semantic search."""

from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingClient(ABC):
    @property
    @abstractmethod
    def dim(self) -> int: ...

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One vector per input text, each of length `dim`."""
