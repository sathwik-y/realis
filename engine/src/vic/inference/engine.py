"""Inference pipeline: documents → endpoint candidates (LLM) → merge → dedup → grade → spec."""

from __future__ import annotations

from ..adapters.embeddings.base import EmbeddingClient
from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from ..crawler.models import CrawledDocument
from .confidence import grade
from .detection import detect
from .embedding_dedup import embedding_dedup
from .merge import merge_candidates
from .models import InferenceResult
from .normalize import build_openapi
from .segmentation import segment_document


class InferenceEngine:
    def __init__(self, *, llm: LLMClient, embeddings: EmbeddingClient) -> None:
        self._llm = llm
        self._embeddings = embeddings

    async def infer(
        self, *, vendor_name: str, documents: list[CrawledDocument], budget: Budget
    ) -> InferenceResult:
        candidates = []
        for doc in documents:
            candidates.extend(await segment_document(self._llm, doc, budget))

        endpoints = merge_candidates(candidates)
        endpoints = await embedding_dedup(endpoints, self._embeddings)
        for endpoint in endpoints:
            endpoint.confidence = grade(endpoint)

        detection = detect(documents)
        spec = build_openapi(vendor_name, endpoints, detection)
        return InferenceResult(spec=spec, endpoints=endpoints, detection=detection)
