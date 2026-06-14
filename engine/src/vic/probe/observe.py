"""Classify a probe outcome by comparing the actual response to the inferred schema.

This is where docs-vs-reality findings are born. `endpoint` only needs a `.response_fields`
attribute, so cassettes can re-run this offline with a lightweight shim.
"""

from __future__ import annotations

from .models import FieldDrift, Observation

_OK_2XX = range(200, 300)


def json_type(value) -> str:
    if isinstance(value, bool):  # bool before int — bool is a subclass of int
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return "unknown"


def _first_object(body):
    if isinstance(body, list):
        return body[0] if body else None
    return body if isinstance(body, dict) else None


def observe(endpoint, status: int, body, error: str | None = None) -> Observation:
    if error:
        return Observation("REQUEST_ERROR", note=error)
    if status == 404:
        return Observation("ENDPOINT_404")
    if status in (401, 403):
        return Observation("AUTH_REQUIRED_BUT_UNDOCUMENTED")
    if status == 429:
        return Observation("RATE_LIMITED")
    if status in (400, 422):
        return Observation("PARAM_REQUIRED_BUT_UNDOCUMENTED", note=str(body)[:200])
    if status not in _OK_2XX:
        return Observation("ERROR_SHAPE", note=f"HTTP {status}")

    expected = {f.name: f for f in endpoint.response_fields}
    if not expected:
        return Observation("MATCH")  # nothing documented to verify

    obj = _first_object(body)
    if not isinstance(obj, dict):
        return Observation(
            "SCHEMA_DRIFT_TYPE", [FieldDrift("$body", "TYPE", "object", json_type(body))]
        )

    drifts: list[FieldDrift] = []
    for name, spec in expected.items():
        if name not in obj:
            drifts.append(FieldDrift(name, "MISSING", spec.type, None))
            continue
        actual_type = json_type(obj[name])
        if actual_type == "null":
            if not spec.nullable:
                drifts.append(FieldDrift(name, "NULLABLE", spec.type, "null"))
        elif actual_type != spec.type and not (spec.type == "number" and actual_type == "integer"):
            drifts.append(FieldDrift(name, "TYPE", spec.type, actual_type))
    for key in obj:
        if key not in expected:
            drifts.append(FieldDrift(key, "EXTRA", None, json_type(obj[key])))

    if not drifts:
        return Observation("MATCH")
    kinds = {d.kind for d in drifts}
    if "TYPE" in kinds:
        outcome = "SCHEMA_DRIFT_TYPE"
    elif "MISSING" in kinds:
        outcome = "SCHEMA_DRIFT_MISSING_FIELD"
    elif "NULLABLE" in kinds:
        outcome = "SCHEMA_DRIFT_NULLABLE"
    else:
        outcome = "SCHEMA_DRIFT_EXTRA_FIELD"
    return Observation(outcome, drifts)
