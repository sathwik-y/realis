"""Merge endpoint candidates from many pages into one inferred endpoint each, tracking conflicts
(e.g. a parameter documented as required on one page and optional on another).
"""

from __future__ import annotations

import re

from .models import Conflict, EndpointCandidate, InferredEndpoint

_PARAM_TOKEN = re.compile(r"[:{<]([^}>/]+)[}>]?")


def normalize_path(path: str) -> str:
    """Lowercase, drop query/fragment + trailing slash, and canonicalize path params to {name}."""
    path = path.split("?")[0].split("#")[0].strip().lower()
    path = _PARAM_TOKEN.sub(lambda m: "{" + m.group(1).strip(":{<>}") + "}", path)
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return path or "/"


def merge_candidates(candidates: list[EndpointCandidate]) -> list[InferredEndpoint]:
    groups: dict[str, list[EndpointCandidate]] = {}
    for c in candidates:
        key = f"{c.method.upper()} {normalize_path(c.path)}"
        groups.setdefault(key, []).append(c)

    merged: list[InferredEndpoint] = []
    for key, group in groups.items():
        method, path = key.split(" ", 1)
        ep = InferredEndpoint(
            method=method, path=path,
            summary=next((c.summary for c in group if c.summary), ""),
            parameters=[], request_fields=[], response_fields=[], evidence=[],
        )

        params: dict[str, object] = {}
        required_claims: dict[str, set] = {}
        for c in group:
            ep.evidence.extend(c.evidence)
            for p in c.parameters:
                required_claims.setdefault(p.name, set()).add(p.required)
                params.setdefault(p.name, p)
        for name, claims in required_claims.items():
            if len(claims) > 1:
                ep.conflicts.append(Conflict(
                    field=f"param:{name}.required",
                    values=sorted(claims, key=str),
                    note="required differs across sources"))
                params[name].required = False  # uncertain → treat as optional
        ep.parameters = list(params.values())

        resp: dict[str, object] = {}
        resp_types: dict[str, set] = {}
        req: dict[str, object] = {}
        for c in group:
            for f in c.response_fields:
                resp_types.setdefault(f.name, set()).add(f.type)
                resp.setdefault(f.name, f)
            for f in c.request_fields:
                req.setdefault(f.name, f)
        for name, types in resp_types.items():
            if len(types) > 1:
                ep.conflicts.append(Conflict(
                    field=f"response:{name}.type",
                    values=sorted(types),
                    note="type differs across sources"))
        ep.response_fields = list(resp.values())
        ep.request_fields = list(req.values())
        merged.append(ep)

    return sorted(merged, key=lambda e: e.key)
