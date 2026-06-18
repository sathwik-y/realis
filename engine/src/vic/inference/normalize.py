"""Build an OpenAPI 3.1 spec from inferred endpoints, annotated with x-veritas metadata."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .models import DetectionResult, EvidenceItem, FieldCandidate, InferredEndpoint

_URL_IN_SAMPLE = re.compile(r"""https?://[^\s"'`<>)\]]+""")


def _same_host(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    return a == b or a.endswith("." + b) or b.endswith("." + a)


def path_from_code_sample(evidence: list[EvidenceItem], host: str | None) -> str | None:
    """The authoritative endpoint path is the path of the request URL shown in a code sample, not
    the LLM's guess (which often mistakes a subdomain for a path — ``api.agify.io`` -> ``/api``).
    Returns the path of the first code-sample URL on the API host, or None if there isn't one."""
    if not host:
        return None
    for ev in evidence:
        if ev.evidence_type != "code_sample":
            continue
        for raw in _URL_IN_SAMPLE.findall(ev.source_quote or ""):
            parsed = urlparse(raw)
            if parsed.netloc and _same_host(parsed.netloc, host):
                return parsed.path or "/"
    return None


def normalize_endpoint_path(path: str, host: str | None) -> str:
    """Normalise an inferred endpoint path: guarantee a leading slash, and drop a leading
    segment that is actually the API host. LLMs sometimes emit the domain as the path (e.g.
    ``/agify.io`` for an API whose root endpoint is just ``/?name=``); the host belongs in
    ``servers``, not the path, so a domain-shaped first segment matching the detected host
    collapses to ``/``."""
    segments = [s for s in ("/" + (path or "").strip().lstrip("/")).split("/") if s]
    if segments and host:
        first = segments[0].lower()
        h = host.strip().lower().rstrip("/")
        if "." in first and (h == first or h.endswith("." + first)):
            segments = segments[1:]
    return "/" + "/".join(segments) if segments else "/"


def _response_schema(fields: list[FieldCandidate]) -> dict:
    props = {}
    for f in fields:
        # OpenAPI 3.1 nullability via a type array.
        props[f.name] = {"type": [f.type, "null"]} if f.nullable else {"type": f.type}
    return {"type": "object", "properties": props} if props else {"type": "object"}


def _request_schema(fields: list[FieldCandidate]) -> dict:
    props = {f.name: {"type": f.type} for f in fields}
    required = [f.name for f in fields if f.required]
    schema: dict = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return schema


def build_openapi(
    vendor_name: str, endpoints: list[InferredEndpoint], detection: DetectionResult
) -> dict:
    paths: dict[str, dict] = {}
    for ep in endpoints:
        operation: dict = {
            "summary": ep.summary,
            "x-veritas": {
                "confidence": ep.confidence,
                "status": "DOCS_ONLY",
                "conflicts": [c.field for c in ep.conflicts],
            },
        }
        if ep.parameters:
            operation["parameters"] = [
                {
                    "name": p.name,
                    "in": p.location,
                    "required": p.required,
                    "schema": {"type": p.type},
                    "description": p.description,
                }
                for p in ep.parameters
            ]
        if ep.request_fields:
            operation["requestBody"] = {
                "content": {"application/json": {"schema": _request_schema(ep.request_fields)}}
            }
        operation["responses"] = {
            "200": {
                "description": "OK",
                "content": {"application/json": {"schema": _response_schema(ep.response_fields)}},
            }
        }
        paths.setdefault(ep.path, {})[ep.method.lower()] = operation

    return {
        "openapi": "3.1.0",
        "info": {"title": vendor_name, "version": "0.0.0-inferred"},
        "servers": [{"url": detection.base_url}] if detection.base_url else [],
        "paths": paths,
        "components": {"schemas": {}},
        "x-veritas-detection": {
            "auth_type": detection.auth_type,
            "sandbox_url": detection.sandbox_url,
            "rate_limits": detection.rate_limits,
        },
    }
