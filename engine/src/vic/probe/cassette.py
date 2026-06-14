"""Replay cassettes (novel). A cassette captures a probe in sanitized form plus the assertion
it proves. `verify_offline` re-derives the outcome from the recorded response with no
credentials and no network — the basis for trustless public attestations.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .observe import observe

_SECRET_HEADERS = {"authorization", "x-api-key", "cookie", "set-cookie"}


def sanitize_headers(headers: dict) -> dict:
    return {k: ("<redacted>" if k.lower() in _SECRET_HEADERS else v) for k, v in headers.items()}


@dataclass
class _ExpectedField:
    name: str
    type: str
    nullable: bool = False


@dataclass
class _Shim:
    response_fields: list


@dataclass
class Cassette:
    method: str
    url: str
    request_headers: dict
    request_body: object
    response_status: int
    response_body: object
    expected_fields: list  # [{name, type, nullable}]
    assertion: dict        # {outcome, drifts}

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, indent=2, default=str)

    @staticmethod
    def from_json(text: str) -> Cassette:
        return Cassette(**json.loads(text))


def build_cassette(
    endpoint, request: dict, response_status, response_body, observation
) -> Cassette:
    return Cassette(
        method=request["method"],
        url=request["url"].split("?")[0],
        request_headers=sanitize_headers(request.get("headers", {})),
        request_body=request.get("body"),
        response_status=response_status,
        response_body=response_body,
        expected_fields=[
            {"name": f.name, "type": f.type, "nullable": f.nullable}
            for f in endpoint.response_fields
        ],
        assertion={
            "outcome": observation.outcome,
            "drifts": [asdict(d) for d in observation.drifts],
        },
    )


def verify_offline(cassette: Cassette) -> bool:
    shim = _Shim(
        [_ExpectedField(f["name"], f["type"], f.get("nullable", False))
         for f in cassette.expected_fields]
    )
    re_derived = observe(shim, cassette.response_status, cassette.response_body)
    return re_derived.outcome == cassette.assertion["outcome"]
