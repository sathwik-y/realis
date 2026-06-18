"""Parameter synthesis. Fills path/query/body from types, substitutes harvested real ids for
id-typed params (chained probing), and emits edge-case variants for exploration.
"""

from __future__ import annotations

import re
import uuid

from .models import ParamSet

_PATH_PARAM = re.compile(r"\{([^}]+)\}")
# Params we must not fabricate: a made-up credential just yields 401 noise. The real auth flow
# (apply_auth) injects a credential the user actually supplied.
_CREDENTIAL = re.compile(
    r"(api[_-]?key|access[_-]?token|auth[_-]?token|secret|password|^key$|^token$)", re.IGNORECASE
)
_DEFAULTS = {
    "string": "example",
    "integer": 1,
    "number": 1.0,
    "boolean": True,
    "array": [],
    "object": {},
}


def _typed(type_: str, edge: str | None = None):
    if edge == "empty":
        return ""
    if edge == "long":
        return "x" * 1024
    if edge == "unicode":
        return "测试-😀-héllo"
    return _DEFAULTS.get(type_, "example")


def _id_value(name: str, harvested: dict):
    ids = harvested.get(name)
    return ids[0] if ids else str(uuid.uuid4())


def synth_param_sets(endpoint, harvested: dict | None = None) -> list[ParamSet]:
    harvested = harvested or {}
    path_params = {n: _id_value(n, harvested) for n in _PATH_PARAM.findall(endpoint.path)}

    query: dict = {}
    for p in endpoint.parameters:
        if p.location == "query" and p.required and not _CREDENTIAL.search(p.name):
            is_id = "id" in p.name.lower()
            query[p.name] = _id_value(p.name, harvested) if is_id else _typed(p.type)
        elif p.location == "path" and p.name not in path_params:
            path_params[p.name] = _id_value(p.name, harvested)

    body = {f.name: _typed(f.type) for f in endpoint.request_fields if f.required} or None
    sets = [ParamSet("happy", path_params, query, body)]

    string_query = [p for p in endpoint.parameters if p.location == "query" and p.type == "string"]
    if string_query:
        for edge in ("empty", "unicode"):
            edged = dict(query)
            for p in string_query:
                edged[p.name] = _typed("string", edge)
            sets.append(ParamSet(f"edge:{edge}", path_params, edged, body))
    return sets
