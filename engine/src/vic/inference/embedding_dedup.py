"""Second-pass dedup: merge endpoints that survived key-merge but are semantically the same
(e.g. the same call documented under slightly different paths). Conservative — high threshold.
"""

from __future__ import annotations

import math

from ..adapters.embeddings.base import EmbeddingClient
from .models import InferredEndpoint


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _absorb(keep: InferredEndpoint, other: InferredEndpoint) -> None:
    keep.evidence.extend(other.evidence)
    keep.conflicts.extend(other.conflicts)
    known_params = {p.name for p in keep.parameters}
    keep.parameters.extend(p for p in other.parameters if p.name not in known_params)
    known_resp = {f.name for f in keep.response_fields}
    keep.response_fields.extend(f for f in other.response_fields if f.name not in known_resp)


async def embedding_dedup(
    endpoints: list[InferredEndpoint], embeddings: EmbeddingClient, threshold: float = 0.985
) -> list[InferredEndpoint]:
    if len(endpoints) < 2:
        return endpoints
    vectors = await embeddings.embed([f"{e.method} {e.path} {e.summary}" for e in endpoints])

    absorbed = [False] * len(endpoints)
    for i in range(len(endpoints)):
        if absorbed[i]:
            continue
        for j in range(i + 1, len(endpoints)):
            if absorbed[j] or endpoints[i].method != endpoints[j].method:
                continue
            if _cosine(vectors[i], vectors[j]) >= threshold:
                _absorb(endpoints[i], endpoints[j])
                absorbed[j] = True
    return [ep for ep, gone in zip(endpoints, absorbed, strict=False) if not gone]
