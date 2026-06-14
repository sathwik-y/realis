"""Per-endpoint verification status + raw confidence, before calibration."""

from __future__ import annotations

_PARTIAL_OUTCOMES = {"AUTH_REQUIRED_BUT_UNDOCUMENTED", "REQUEST_ERROR", "RATE_LIMITED"}


def compute_status(endpoint, probe_result) -> str:
    if probe_result is None or not probe_result.ran:
        if probe_result is not None and probe_result.safety_class == "BLOCKED":
            return "BLOCKED"
        return "DOCS_ONLY"
    first = probe_result.records[0].outcome if probe_result.records else None
    if first == "ENDPOINT_404":
        return "BROKEN_IN_DOCS"
    if first in _PARTIAL_OUTCOMES:
        return "PARTIAL"
    return "VERIFIED"


def raw_confidence(endpoint, status: str, probe_result) -> float:
    """Confidence in the *final* spec for this endpoint. Probing observed reality, so a verified
    endpoint is highly trusted even when docs were wrong (we corrected them)."""
    pre = endpoint.confidence
    if status == "VERIFIED":
        first = probe_result.records[0].outcome
        return 0.95 if first == "MATCH" else 0.9
    if status == "PARTIAL":
        return 0.5
    if status == "BROKEN_IN_DOCS":
        return 0.1
    if status == "BLOCKED":
        return round(pre * 0.8, 3)
    return pre  # DOCS_ONLY — confidence stays evidence-based
