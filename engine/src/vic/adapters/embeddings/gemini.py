"""Gemini embeddings (google-genai). Output dimensionality is set to match the pgvector column."""

from __future__ import annotations

from .base import EmbeddingClient


class GeminiEmbeddingClient(EmbeddingClient):
    def __init__(self, *, api_key: str, model: str, dim: int) -> None:
        from google import genai  # lazy

        if not api_key:
            raise ValueError("GEMINI_API_KEY is required for EMBEDDING_PROVIDER=gemini")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    async def embed(self, texts: list[str]) -> list[list[float]]:
        from google.genai import types  # lazy

        resp = await self._client.aio.models.embed_content(
            model=self._model,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=self._dim),
        )
        return [list(e.values) for e in resp.embeddings]
