"""Probe data shapes + the safety taxonomy."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class SafetyClass(StrEnum):
    SAFE_READ = "SAFE_READ"
    WRITE_REVERSIBLE = "WRITE_REVERSIBLE"
    WRITE_IRREVERSIBLE = "WRITE_IRREVERSIBLE"
    DESTRUCTIVE = "DESTRUCTIVE"
    UNKNOWN = "UNKNOWN"


@dataclass
class ProbeRequest:
    method: str
    url: str
    headers: dict = field(default_factory=dict)
    query: dict = field(default_factory=dict)
    body: dict | None = None

    def to_record(self) -> dict:
        return {
            "method": self.method,
            "url": self.url,
            "headers": self.headers,
            "query": self.query,
            "body": self.body,
        }


@dataclass
class ProbeResponse:
    status: int
    headers: dict
    body: object  # parsed JSON or text
    latency_ms: int
    error: str | None = None

    def to_record(self) -> dict:
        return {
            "status": self.status,
            "headers": self.headers,
            "body": self.body,
            "error": self.error,
        }


@dataclass
class FieldDrift:
    field: str
    kind: str  # TYPE | MISSING | EXTRA | NULLABLE
    expected: str | None
    actual: str | None


@dataclass
class Observation:
    outcome: str
    drifts: list[FieldDrift] = field(default_factory=list)
    note: str = ""


@dataclass
class ParamSet:
    label: str  # "happy" | "edge:empty" | ...
    path_params: dict
    query: dict
    body: dict | None


@dataclass
class ProbeRecord:
    endpoint_key: str
    attempt_number: int
    request: dict
    response: dict
    latency_ms: int
    outcome: str
    drifts: list
    prev_entry_hash: str | None
    entry_hash: str
    cassette_s3_key: str | None = None


@dataclass
class ProbeEndpointResult:
    endpoint_key: str
    safety_class: str
    ran: bool
    records: list[ProbeRecord]
