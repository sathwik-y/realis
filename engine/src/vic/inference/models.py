"""Inference data shapes — candidates from the LLM, then merged into inferred endpoints."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EvidenceItem:
    evidence_type: str  # code_sample | prose | example_response | openapi_link | changelog
    source_url: str
    source_quote: str
    llm_confidence: float
    page_screenshot_s3_key: str | None = None


@dataclass
class ParamCandidate:
    name: str
    location: str  # query | path | header | cookie
    required: bool
    type: str
    description: str = ""


@dataclass
class FieldCandidate:
    name: str
    type: str
    required: bool = False
    nullable: bool = False


@dataclass
class EndpointCandidate:
    method: str
    path: str
    summary: str
    parameters: list[ParamCandidate]
    request_fields: list[FieldCandidate]
    response_fields: list[FieldCandidate]
    evidence: list[EvidenceItem]


@dataclass
class Conflict:
    field: str       # e.g. "param:user_id.required"
    values: list     # the differing claims
    note: str


@dataclass
class InferredEndpoint:
    method: str
    path: str
    summary: str
    parameters: list[ParamCandidate]
    request_fields: list[FieldCandidate]
    response_fields: list[FieldCandidate]
    evidence: list[EvidenceItem]
    conflicts: list[Conflict] = field(default_factory=list)
    confidence: float = 0.0

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"


@dataclass
class DetectionResult:
    base_url: str | None
    sandbox_url: str | None
    auth_type: str  # OAUTH2 | API_KEY | BEARER | BASIC | UNKNOWN
    rate_limits: list[str]


@dataclass
class InferenceResult:
    spec: dict
    endpoints: list[InferredEndpoint]
    detection: DetectionResult
