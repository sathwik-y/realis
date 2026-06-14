"""Semantic diff (novel). Compares two verified specs and classifies each change as
breaking/non-breaking — not just "something changed". Drives auto-SemVer and drift events.
"""

from __future__ import annotations

from ..emit.spec_view import OperationView, iter_operations
from .models import Change


def _by_key(spec: dict) -> dict[str, OperationView]:
    return {f"{op.method} {op.path}": op for op in iter_operations(spec)}


def _is_nullable(t) -> bool:
    return isinstance(t, list) and "null" in t


def _diff_operation(key: str, a: OperationView, b: OperationView) -> list[Change]:
    changes: list[Change] = []

    def add(kind: str, detail: str, breaking: bool, impact: str) -> None:
        changes.append(Change(kind, key, detail, breaking, impact))

    a_params = {p["name"]: p for p in a.query_params}
    b_params = {p["name"]: p for p in b.query_params}
    for name in b_params.keys() - a_params.keys():
        if b_params[name]["required"]:
            add("ADDED_REQUIRED_PARAM", f"new required param `{name}`", True, "MAJOR")
        else:
            add("ADDED_OPTIONAL_PARAM", f"new optional param `{name}`", False, "MINOR")
    for name in a_params.keys() - b_params.keys():
        add("REMOVED_PARAM", f"param `{name}` removed", True, "MAJOR")

    a_resp = {k: v.get("type") for k, v in a.response_props.items()}
    b_resp = {k: v.get("type") for k, v in b.response_props.items()}
    for name in b_resp.keys() - a_resp.keys():
        add("RESPONSE_FIELD_ADDED", f"response field `{name}` added", False, "MINOR")
    for name in a_resp.keys() - b_resp.keys():
        add("RESPONSE_FIELD_REMOVED", f"response field `{name}` removed", True, "MAJOR")
    for name in a_resp.keys() & b_resp.keys():
        ta, tb = a_resp[name], b_resp[name]
        if ta == tb:
            continue
        if not _is_nullable(ta) and _is_nullable(tb):
            add("RESPONSE_FIELD_NULLABLE", f"`{name}` became nullable", True, "MAJOR")
        elif _is_nullable(ta) and not _is_nullable(tb):
            add("RESPONSE_FIELD_NULLABLE", f"`{name}` no longer nullable", False, "PATCH")
        else:
            add("RESPONSE_FIELD_TYPE_CHANGED", f"`{name}` type {ta} -> {tb}", True, "MAJOR")
    return changes


def semantic_diff(prev_spec: dict, curr_spec: dict) -> list[Change]:
    prev, curr = _by_key(prev_spec), _by_key(curr_spec)
    changes: list[Change] = []
    for key in sorted(curr.keys() - prev.keys()):
        changes.append(Change("ADDED_ENDPOINT", key, f"new endpoint {key}", False, "MINOR"))
    for key in sorted(prev.keys() - curr.keys()):
        changes.append(Change("REMOVED_ENDPOINT", key, f"endpoint {key} removed", True, "MAJOR"))
    for key in sorted(prev.keys() & curr.keys()):
        changes.extend(_diff_operation(key, prev[key], curr[key]))
    return changes
