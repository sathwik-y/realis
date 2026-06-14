"""Patch the inferred spec with observed truth and x-veritas verification metadata."""

from __future__ import annotations

import copy


def _response_props(operation: dict) -> dict | None:
    schema = (
        operation.get("responses", {}).get("200", {})
        .get("content", {}).get("application/json", {}).get("schema", {})
    )
    return schema.get("properties")


def _apply_corrections(operation: dict, findings: list) -> None:
    props = _response_props(operation)
    if props is None:
        return
    for f in findings:
        drift = f.drift
        if not drift:
            continue
        field, kind, actual = drift["field"], drift["kind"], drift.get("actual")
        if kind == "TYPE" and field in props:
            props[field] = {"type": actual}
        elif kind == "EXTRA":
            props[field] = {"type": actual}
        elif kind == "MISSING" and field in props:
            del props[field]
        elif kind == "NULLABLE" and field in props:
            t = props[field].get("type", "string")
            if not isinstance(t, list):
                props[field] = {"type": [t, "null"]}


def finalize_spec(spec: dict, endpoint_status: dict, findings: list) -> dict:
    spec = copy.deepcopy(spec)
    confirmed_by_key: dict[str, list] = {}
    for f in findings:
        if f.confirmed:
            confirmed_by_key.setdefault(f.endpoint_key, []).append(f)

    for path, methods in spec.get("paths", {}).items():
        for method, operation in methods.items():
            key = f"{method.upper()} {path}"
            status = endpoint_status.get(key)
            xv = operation.setdefault("x-veritas", {})
            if status:
                xv["status"] = status["status"]
                xv["confidence"] = status["confidence"]
            endpoint_findings = confirmed_by_key.get(key, [])
            xv["findings"] = [
                {
                    "outcome": f.outcome,
                    "field": (f.drift or {}).get("field"),
                    "severity": f.severity,
                }
                for f in endpoint_findings
            ]
            _apply_corrections(operation, endpoint_findings)

    spec["x-veritas-findings"] = [
        {"endpoint": f.endpoint_key, "outcome": f.outcome, "severity": f.severity}
        for f in findings if f.confirmed
    ]
    return spec
