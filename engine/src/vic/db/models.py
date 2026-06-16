"""SQLAlchemy models mapped onto the Flyway-owned schema (see V1__init.sql).

Column names mirror the SQL exactly; `tests/test_schema_parity.py` asserts every mapped table
and column exists in the live database, so these can never silently drift from the contract.
"""

from __future__ import annotations

import datetime
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )


def _ts(**kw) -> Mapped[datetime.datetime]:
    return mapped_column(DateTime(timezone=True), **kw)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _pk()
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    plan: Mapped[str] = mapped_column(Text, server_default=text("'FREE'"))
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class UserLlmKey(Base):
    __tablename__ = "user_llm_keys"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(Text)  # anthropic | openai | gemini
    model: Mapped[str] = mapped_column(Text)
    key_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Vendor(Base):
    __tablename__ = "vendors"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    docs_url: Mapped[str] = mapped_column(Text)
    sandbox_base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    prod_base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_type: Mapped[str] = mapped_column(Text, server_default=text("'UNKNOWN'"))
    schedule_cron: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[uuid.UUID] = _pk()
    vendor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(Text, server_default=text("'PENDING_CONFIRM'"))
    trigger: Mapped[str] = mapped_column(Text, server_default=text("'MANUAL'"))
    cost_estimate_usd: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    cost_actual_usd: Mapped[float] = mapped_column(Numeric(10, 4), server_default=text("0"))
    cost_breakdown: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    max_usd: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    max_probes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progress: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime.datetime | None] = _ts(nullable=True)
    completed_at: Mapped[datetime.datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[uuid.UUID] = _pk()
    vendor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"))
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    url: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(Text)
    s3_key_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    s3_key_screenshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    crawl_pass: Mapped[int] = mapped_column(Integer)
    fetched_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Endpoint(Base):
    __tablename__ = "endpoints"
    id: Mapped[uuid.UUID] = _pk()
    vendor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"))
    method: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text)
    unique_key: Mapped[str] = mapped_column(Text, unique=True)
    safety_class: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_policy: Mapped[str] = mapped_column(Text, server_default=text("'READ_ONLY'"))
    verified_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_seen_at: Mapped[datetime.datetime] = _ts(server_default=func.now())
    last_verified_at: Mapped[datetime.datetime | None] = _ts(nullable=True)


class EndpointEvidence(Base):
    __tablename__ = "endpoint_evidence"
    id: Mapped[uuid.UUID] = _pk()
    endpoint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("endpoints.id", ondelete="CASCADE"))
    evidence_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    source_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class InferredSpec(Base):
    __tablename__ = "inferred_specs"
    id: Mapped[uuid.UUID] = _pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class ProbeResult(Base):
    __tablename__ = "probe_results"
    id: Mapped[uuid.UUID] = _pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    endpoint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("endpoints.id", ondelete="CASCADE"))
    attempt_number: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    request: Mapped[dict] = mapped_column(JSONB)
    response: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    prev_entry_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_hash: Mapped[str] = mapped_column(Text)
    cassette_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    sanitized: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[uuid.UUID] = _pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    endpoint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("endpoints.id", ondelete="CASCADE"))
    severity: Mapped[str | None] = mapped_column(Text, nullable=True)
    claim_in_docs: Mapped[str | None] = mapped_column(Text, nullable=True)
    claim_in_docs_evidence_ids: Mapped[list | None] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=True
    )
    observed_reality: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_reality_probe_ids: Mapped[list | None] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=True
    )
    suggested_correction: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_status: Mapped[str] = mapped_column(Text, server_default=text("'OPEN'"))
    public_finding_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    adversarial_votes: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    attestation_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class PublicFinding(Base):
    __tablename__ = "public_findings"
    id: Mapped[uuid.UUID] = _pk()
    source_finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE")
    )
    vendor_name: Mapped[str] = mapped_column(Text)
    endpoint_method: Mapped[str] = mapped_column(Text)
    endpoint_path: Mapped[str] = mapped_column(Text)
    severity: Mapped[str | None] = mapped_column(Text, nullable=True)
    redacted_claim_docs: Mapped[str | None] = mapped_column(Text, nullable=True)
    redacted_observed_reality: Mapped[str | None] = mapped_column(Text, nullable=True)
    reproduction_steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding: Mapped[list | None] = mapped_column(Vector(1536), nullable=True)
    upvotes: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    dispute_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    is_takedown: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    attestation_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    attestation_signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    attestation_pubkey: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class DriftEvent(Base):
    __tablename__ = "drift_events"
    id: Mapped[uuid.UUID] = _pk()
    vendor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"))
    endpoint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("endpoints.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    prev_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    curr_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    breaking: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    semver_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    notified_at: Mapped[datetime.datetime | None] = _ts(nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class GeneratedArtifact(Base):
    __tablename__ = "generated_artifacts"
    id: Mapped[uuid.UUID] = _pk()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"))
    artifact_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    s3_key: Mapped[str] = mapped_column(Text)
    version_tag: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class SandboxCredential(Base):
    __tablename__ = "sandbox_credentials"
    id: Mapped[uuid.UUID] = _pk()
    vendor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"))
    encrypted_payload: Mapped[bytes] = mapped_column(LargeBinary)
    kms_key_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())
    last_used_at: Mapped[datetime.datetime | None] = _ts(nullable=True)


class CalibrationSample(Base):
    __tablename__ = "calibration_samples"
    id: Mapped[uuid.UUID] = _pk()
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=True
    )
    endpoint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("endpoints.id", ondelete="CASCADE"), nullable=True
    )
    predicted: Mapped[float] = mapped_column(Float)
    actual: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class CalibrationModel(Base):
    __tablename__ = "calibration_models"
    id: Mapped[uuid.UUID] = _pk()
    fitted_params: Mapped[dict] = mapped_column(JSONB)
    n_samples: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class Attestation(Base):
    __tablename__ = "attestations"
    id: Mapped[uuid.UUID] = _pk()
    finding_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("findings.id", ondelete="CASCADE"))
    manifest: Mapped[dict] = mapped_column(JSONB)
    signature: Mapped[str] = mapped_column(Text)
    pubkey: Mapped[str] = mapped_column(Text)
    s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())


class ApiToken(Base):
    __tablename__ = "api_tokens"
    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = _ts(server_default=func.now())
    last_used_at: Mapped[datetime.datetime | None] = _ts(nullable=True)
