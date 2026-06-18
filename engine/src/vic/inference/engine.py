"""Inference pipeline: documents → endpoint candidates (LLM) → merge → dedup → grade → spec."""

from __future__ import annotations

from urllib.parse import urlparse

from ..adapters.embeddings.base import EmbeddingClient
from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from ..crawler.models import CrawledDocument
from .confidence import grade, is_substantiated
from .detection import detect
from .embedding_dedup import embedding_dedup
from .merge import merge_candidates
from .models import InferenceResult
from .normalize import build_openapi, normalize_endpoint_path, path_from_code_sample
from .segmentation import segment_document


class InferenceEngine:
    def __init__(self, *, llm: LLMClient, embeddings: EmbeddingClient) -> None:
        self._llm = llm
        self._embeddings = embeddings

    async def infer(
        self, *, vendor_name: str, documents: list[CrawledDocument], budget: Budget
    ) -> InferenceResult:
        detection = detect(documents)
        host = urlparse(detection.base_url).netloc if detection.base_url else None

        candidates = []
        for doc in documents:
            for candidate in await segment_document(self._llm, doc, budget):
                # Prefer the path of the request URL in a code sample (ground truth) over the LLM's
                # guess, then normalize — the host belongs in `servers`, not the path.
                sample_path = path_from_code_sample(candidate.evidence, host)
                candidate.path = normalize_endpoint_path(sample_path or candidate.path, host)
                candidates.append(candidate)

        endpoints = merge_candidates(candidates)
        endpoints = await embedding_dedup(endpoints, self._embeddings)
        # Drop endpoints seen only in prose — hallucinations the LLM invents from non-API pages
        # (login forms, marketing copy). A real endpoint has a code sample / example / spec link.
        endpoints = [e for e in endpoints if is_substantiated(e)]
        for endpoint in endpoints:
            endpoint.confidence = grade(endpoint)

        spec = build_openapi(vendor_name, endpoints, detection)
        return InferenceResult(spec=spec, endpoints=endpoints, detection=detection)
