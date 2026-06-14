"""Turn probe drifts and error outcomes into structured docs-vs-reality findings."""

from __future__ import annotations

from .models import Finding

_DRIFT_SEVERITY = {
    "TYPE": "MAJOR",
    "MISSING": "MAJOR",
    "NULLABLE": "MINOR",
    "EXTRA": "INFO",
}
_OUTCOME_SEVERITY = {
    "ENDPOINT_404": "CRITICAL",
    "AUTH_REQUIRED_BUT_UNDOCUMENTED": "MAJOR",
    "PARAM_REQUIRED_BUT_UNDOCUMENTED": "MAJOR",
    "ERROR_SHAPE": "MINOR",
}
_DRIFT_OUTCOME = {
    "TYPE": "SCHEMA_DRIFT_TYPE",
    "MISSING": "SCHEMA_DRIFT_MISSING_FIELD",
    "NULLABLE": "SCHEMA_DRIFT_NULLABLE",
    "EXTRA": "SCHEMA_DRIFT_EXTRA_FIELD",
}


def _refs(record):
    return [record.entry_hash], ([record.cassette_s3_key] if record.cassette_s3_key else [])


def _drift_finding(endpoint, drift, record) -> Finding:
    field, kind = drift["field"], drift["kind"]
    expected, actual = drift.get("expected"), drift.get("actual")
    if kind == "TYPE":
        claim = f"Field `{field}` is documented as {expected}."
        observed = f"Field `{field}` is actually returned as {actual}."
        correction = f"Change `{field}` type to {actual}."
    elif kind == "MISSING":
        claim = f"Field `{field}` is documented as part of the response."
        observed = f"Field `{field}` is absent from the actual response."
        correction = f"Remove `{field}` from the response schema or mark it optional."
    elif kind == "NULLABLE":
        claim = f"Field `{field}` is documented as non-nullable {expected}."
        observed = f"Field `{field}` was returned as null."
        correction = f"Mark `{field}` as nullable."
    else:  # EXTRA
        claim = f"Field `{field}` is not documented."
        observed = f"Field `{field}` ({actual}) is present in the actual response."
        correction = f"Add `{field}` ({actual}) to the response schema."
    hashes, cassettes = _refs(record)
    return Finding(
        endpoint_key=endpoint.key, severity=_DRIFT_SEVERITY[kind], outcome=_DRIFT_OUTCOME[kind],
        claim_in_docs=claim, observed_reality=observed, suggested_correction=correction,
        llm_explanation=f"{claim} {observed}", drift=drift,
        probe_entry_hashes=hashes, cassette_s3_keys=cassettes,
    )


def _outcome_finding(endpoint, record) -> Finding | None:
    outcome = record.outcome
    if outcome not in _OUTCOME_SEVERITY:
        return None
    messages = {
        "ENDPOINT_404": (
            f"Docs reference {endpoint.key}.",
            f"{endpoint.key} returned 404 — the endpoint does not exist.",
            "Remove this endpoint from the spec or correct its path.",
        ),
        "AUTH_REQUIRED_BUT_UNDOCUMENTED": (
            "Docs imply this endpoint is callable with the provided auth.",
            "Endpoint returned 401/403 — authentication is required.",
            "Document the required authentication for this endpoint.",
        ),
        "PARAM_REQUIRED_BUT_UNDOCUMENTED": (
            "Docs indicate the request as sent is valid.",
            "Endpoint rejected the request (400/422).",
            "A required parameter appears to be undocumented.",
        ),
        "ERROR_SHAPE": (
            "Error response shape is undocumented.",
            f"Endpoint returned an undocumented error: {record.outcome}.",
            "Document the error response schema.",
        ),
    }
    claim, observed, correction = messages[outcome]
    hashes, cassettes = _refs(record)
    return Finding(
        endpoint_key=endpoint.key, severity=_OUTCOME_SEVERITY[outcome], outcome=outcome,
        claim_in_docs=claim, observed_reality=observed, suggested_correction=correction,
        llm_explanation=f"{claim} {observed}", drift=None,
        probe_entry_hashes=hashes, cassette_s3_keys=cassettes,
    )


def generate_findings(endpoint, probe_result) -> list[Finding]:
    findings: list[Finding] = []
    seen_drifts: set = set()
    seen_outcomes: set = set()
    for record in probe_result.records:
        for drift in record.drifts:
            key = (drift["field"], drift["kind"])
            if key not in seen_drifts:
                seen_drifts.add(key)
                findings.append(_drift_finding(endpoint, drift, record))
        if record.outcome not in seen_outcomes:
            outcome_finding = _outcome_finding(endpoint, record)
            if outcome_finding:
                seen_outcomes.add(record.outcome)
                findings.append(outcome_finding)
    return findings
