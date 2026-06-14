"""A flat, generator-friendly view over the verified OpenAPI spec."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


@dataclass
class OperationView:
    method: str            # GET
    path: str              # /users/{uid}
    op_id: str             # get_users_uid
    summary: str
    path_params: list[str]
    query_params: list[dict]   # [{name, type, required}]
    response_props: dict       # {field: {"type": ...}}
    findings: list             # [{outcome, field, severity}]
    status: str
    confidence: float

    @property
    def gotchas(self) -> list[str]:
        out = []
        for f in self.findings:
            field = f.get("field")
            label = f"`{field}`: {f['outcome']}" if field else f["outcome"]
            out.append(label)
        return out


def _op_id(method: str, path: str) -> str:
    tokens = re.findall(r"[a-zA-Z0-9]+", path)
    return "_".join([method.lower(), *[t.lower() for t in tokens]]) or method.lower()


def iter_operations(spec: dict) -> list[OperationView]:
    views: list[OperationView] = []
    for path, methods in spec.get("paths", {}).items():
        for method, op in methods.items():
            if method.lower() not in _HTTP_METHODS:
                continue
            params = op.get("parameters", [])
            query = [
                {"name": p["name"], "type": p.get("schema", {}).get("type", "string"),
                 "required": p.get("required", False)}
                for p in params if p.get("in") == "query"
            ]
            path_params = [p["name"] for p in params if p.get("in") == "path"] \
                or re.findall(r"\{([^}]+)\}", path)
            schema = (
                op.get("responses", {}).get("200", {}).get("content", {})
                .get("application/json", {}).get("schema", {})
            )
            xv = op.get("x-veritas", {})
            views.append(OperationView(
                method=method.upper(), path=path, op_id=_op_id(method, path),
                summary=op.get("summary", ""), path_params=path_params, query_params=query,
                response_props=schema.get("properties", {}), findings=xv.get("findings", []),
                status=xv.get("status", "DOCS_ONLY"), confidence=xv.get("confidence", 0.0),
            ))
    return views
