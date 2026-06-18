"""Pre-grade an inferred endpoint's confidence from evidence strength, before any probing."""

from __future__ import annotations

from .models import InferredEndpoint

_WEIGHTS = {
    "openapi_link": 0.95,
    "code_sample": 0.9,
    "example_response": 0.85,
    "changelog": 0.6,
    "prose": 0.5,
}

# Evidence that actually demonstrates an endpoint exists (a request/response/spec/changelog entry),
# as opposed to a passing prose mention. An endpoint backed only by prose is hallucination-prone —
# the LLM turning a login or marketing page into a fake endpoint — so it isn't emitted.
_SUBSTANTIATING = {"openapi_link", "code_sample", "example_response", "changelog"}


def is_substantiated(endpoint: InferredEndpoint) -> bool:
    return any(e.evidence_type in _SUBSTANTIATING for e in endpoint.evidence)


def grade(endpoint: InferredEndpoint) -> float:
    if not endpoint.evidence:
        return 0.2
    best = max(_WEIGHTS.get(e.evidence_type, 0.5) for e in endpoint.evidence)
    boost = min(0.05 * (len(endpoint.evidence) - 1), 0.1)
    penalty = 0.15 * len(endpoint.conflicts)
    return round(max(0.0, min(1.0, best + boost - penalty)), 3)
