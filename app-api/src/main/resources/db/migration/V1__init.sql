-- V1__init.sql — full schema for the Verifying Integration Compiler.
-- This file is the single source of truth for the database. The Python engine maps
-- SQLAlchemy models onto it and a parity test guards against drift.
--
-- Enum-like columns are TEXT + CHECK (not native ENUM) so both Hibernate
-- (@Enumerated STRING) and SQLAlchemy map them frictionlessly and they stay easy to evolve.

CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------------
-- users
-- ---------------------------------------------------------------------------
CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    plan          TEXT NOT NULL DEFAULT 'FREE' CHECK (plan IN ('FREE', 'PAID')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- vendors  (last_run_id FK added at the end — circular with runs)
-- ---------------------------------------------------------------------------
CREATE TABLE vendors (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name             TEXT NOT NULL,
    docs_url         TEXT NOT NULL,
    sandbox_base_url TEXT,
    prod_base_url    TEXT,
    auth_type        TEXT NOT NULL DEFAULT 'UNKNOWN'
                       CHECK (auth_type IN ('OAUTH2', 'API_KEY', 'BEARER', 'BASIC', 'UNKNOWN')),
    schedule_cron    TEXT,
    last_run_id      UUID,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_vendors_user_id ON vendors (user_id);

-- ---------------------------------------------------------------------------
-- runs
-- ---------------------------------------------------------------------------
CREATE TABLE runs (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id         UUID NOT NULL REFERENCES vendors (id) ON DELETE CASCADE,
    status            TEXT NOT NULL DEFAULT 'PENDING_CONFIRM'
                        CHECK (status IN ('PENDING_CONFIRM', 'CRAWLING', 'INFERRING', 'PROBING',
                                          'VERIFYING', 'EMITTING', 'COMPLETED', 'FAILED', 'CANCELLED')),
    trigger           TEXT NOT NULL DEFAULT 'MANUAL'
                        CHECK (trigger IN ('MANUAL', 'SCHEDULED', 'WEBHOOK')),
    cost_estimate_usd NUMERIC(10, 4),
    cost_actual_usd   NUMERIC(10, 4) NOT NULL DEFAULT 0,
    cost_breakdown    JSONB,
    max_usd           NUMERIC(10, 4),   -- budget ceiling, user-confirmed
    max_probes        INT,              -- budget ceiling
    progress          JSONB,            -- current stage progress, streamed over SSE
    error             TEXT,
    started_at        TIMESTAMPTZ,
    completed_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_runs_vendor_id ON runs (vendor_id);
CREATE INDEX idx_runs_status ON runs (status);

-- ---------------------------------------------------------------------------
-- documents
-- ---------------------------------------------------------------------------
CREATE TABLE documents (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id         UUID NOT NULL REFERENCES vendors (id) ON DELETE CASCADE,
    run_id            UUID REFERENCES runs (id) ON DELETE SET NULL,
    url               TEXT NOT NULL,
    content_hash      TEXT NOT NULL,
    s3_key_html       TEXT,
    s3_key_screenshot TEXT,
    crawl_pass        INT NOT NULL,
    fetched_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_documents_vendor_id ON documents (vendor_id);
CREATE INDEX idx_documents_content_hash ON documents (content_hash);

-- ---------------------------------------------------------------------------
-- endpoints
-- ---------------------------------------------------------------------------
CREATE TABLE endpoints (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id           UUID NOT NULL REFERENCES vendors (id) ON DELETE CASCADE,
    method              TEXT NOT NULL,
    path                TEXT NOT NULL,
    unique_key          TEXT NOT NULL UNIQUE,   -- vendor_id + method + path
    safety_class        TEXT CHECK (safety_class IN ('SAFE_READ', 'WRITE_REVERSIBLE',
                                    'WRITE_IRREVERSIBLE', 'DESTRUCTIVE', 'UNKNOWN')),
    user_policy         TEXT NOT NULL DEFAULT 'READ_ONLY'
                          CHECK (user_policy IN ('READ_ONLY', 'READ_WRITE_WITH_CLEANUP', 'SKIP')),
    verified_confidence DOUBLE PRECISION,
    status              TEXT CHECK (status IN ('VERIFIED', 'PARTIAL', 'DOCS_ONLY',
                                    'BROKEN_IN_DOCS', 'BLOCKED')),
    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_verified_at    TIMESTAMPTZ
);
CREATE INDEX idx_endpoints_vendor_id ON endpoints (vendor_id);

-- ---------------------------------------------------------------------------
-- endpoint_evidence
-- ---------------------------------------------------------------------------
CREATE TABLE endpoint_evidence (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    endpoint_id        UUID NOT NULL REFERENCES endpoints (id) ON DELETE CASCADE,
    evidence_type      TEXT CHECK (evidence_type IN ('code_sample', 'prose', 'example_response',
                                   'openapi_link', 'changelog')),
    source_document_id UUID REFERENCES documents (id) ON DELETE SET NULL,
    source_quote       TEXT,
    llm_confidence     DOUBLE PRECISION
);
CREATE INDEX idx_endpoint_evidence_endpoint_id ON endpoint_evidence (endpoint_id);

-- ---------------------------------------------------------------------------
-- inferred_specs
-- ---------------------------------------------------------------------------
CREATE TABLE inferred_specs (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id     UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    payload    JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_inferred_specs_run_id ON inferred_specs (run_id);

-- ---------------------------------------------------------------------------
-- probe_results  (crypto-chained audit log; + cassette columns)
-- ---------------------------------------------------------------------------
CREATE TABLE probe_results (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id          UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    endpoint_id     UUID NOT NULL REFERENCES endpoints (id) ON DELETE CASCADE,
    attempt_number  INT NOT NULL DEFAULT 1,
    request         JSONB NOT NULL,
    response        JSONB,
    latency_ms      INT,
    outcome         TEXT CHECK (outcome IN ('MATCH', 'SCHEMA_DRIFT_NULLABLE', 'SCHEMA_DRIFT_TYPE',
                       'SCHEMA_DRIFT_MISSING_FIELD', 'SCHEMA_DRIFT_EXTRA_FIELD',
                       'AUTH_REQUIRED_BUT_UNDOCUMENTED', 'PARAM_REQUIRED_BUT_UNDOCUMENTED',
                       'RATE_LIMITED', 'ENDPOINT_404', 'ERROR_SHAPE', 'REQUEST_ERROR')),
    prev_entry_hash TEXT,
    entry_hash      TEXT NOT NULL,
    cassette_s3_key TEXT,                              -- novel: replay cassette
    sanitized       BOOLEAN NOT NULL DEFAULT FALSE,    -- novel: creds/PII scrubbed
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_probe_results_run_id ON probe_results (run_id);
CREATE INDEX idx_probe_results_endpoint_id ON probe_results (endpoint_id);

-- ---------------------------------------------------------------------------
-- findings  (public_finding_id FK added at the end — circular with public_findings)
-- ---------------------------------------------------------------------------
CREATE TABLE findings (
    id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id                     UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    endpoint_id                UUID NOT NULL REFERENCES endpoints (id) ON DELETE CASCADE,
    severity                   TEXT CHECK (severity IN ('INFO', 'MINOR', 'MAJOR', 'CRITICAL')),
    claim_in_docs              TEXT,
    claim_in_docs_evidence_ids UUID[],
    observed_reality           TEXT,
    observed_reality_probe_ids UUID[],
    suggested_correction       TEXT,
    llm_explanation            TEXT,
    user_status                TEXT NOT NULL DEFAULT 'OPEN'
                                 CHECK (user_status IN ('OPEN', 'DISPUTED', 'DISMISSED', 'PROMOTED_PUBLIC')),
    public_finding_id          UUID,
    adversarial_votes          JSONB,                          -- novel: skeptic votes
    confirmed                  BOOLEAN NOT NULL DEFAULT FALSE,  -- novel: survived adversarial pass
    attestation_s3_key         TEXT,                            -- novel: signed bundle
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_findings_run_id ON findings (run_id);
CREATE INDEX idx_findings_endpoint_id ON findings (endpoint_id);
CREATE INDEX idx_findings_user_status ON findings (user_status);

-- ---------------------------------------------------------------------------
-- public_findings  (semantic search via pgvector)
-- ---------------------------------------------------------------------------
CREATE TABLE public_findings (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_finding_id        UUID NOT NULL REFERENCES findings (id) ON DELETE CASCADE,
    vendor_name              TEXT NOT NULL,
    endpoint_method          TEXT NOT NULL,
    endpoint_path            TEXT NOT NULL,
    severity                 TEXT CHECK (severity IN ('INFO', 'MINOR', 'MAJOR', 'CRITICAL')),
    redacted_claim_docs      TEXT,
    redacted_observed_reality TEXT,
    reproduction_steps       TEXT,
    embedding                VECTOR(1536),
    upvotes                  INT NOT NULL DEFAULT 0,
    dispute_count            INT NOT NULL DEFAULT 0,
    is_takedown              BOOLEAN NOT NULL DEFAULT FALSE,
    attestation_s3_key       TEXT,        -- novel
    attestation_signature    TEXT,        -- novel
    attestation_pubkey       TEXT,        -- novel
    published_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_public_findings_vendor_name ON public_findings (vendor_name);
CREATE INDEX idx_public_findings_published_at ON public_findings (published_at);
CREATE INDEX idx_public_findings_embedding ON public_findings USING hnsw (embedding vector_cosine_ops);

-- ---------------------------------------------------------------------------
-- drift_events  (+ breaking-change / semver columns)
-- ---------------------------------------------------------------------------
CREATE TABLE drift_events (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id     UUID NOT NULL REFERENCES vendors (id) ON DELETE CASCADE,
    endpoint_id   UUID REFERENCES endpoints (id) ON DELETE SET NULL,
    event_type    TEXT CHECK (event_type IN ('DOCS_CHANGED', 'BEHAVIOR_CHANGED',
                                'ENDPOINT_REMOVED', 'ENDPOINT_ADDED')),
    prev_run_id   UUID REFERENCES runs (id) ON DELETE SET NULL,
    curr_run_id   UUID REFERENCES runs (id) ON DELETE SET NULL,
    summary       TEXT,
    breaking      BOOLEAN NOT NULL DEFAULT FALSE,   -- novel
    semver_impact TEXT CHECK (semver_impact IN ('MAJOR', 'MINOR', 'PATCH', 'NONE')),  -- novel
    notified_at   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_drift_events_vendor_id ON drift_events (vendor_id);

-- ---------------------------------------------------------------------------
-- generated_artifacts
-- ---------------------------------------------------------------------------
CREATE TABLE generated_artifacts (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id        UUID NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    artifact_type TEXT CHECK (artifact_type IN ('PYTHON_SDK', 'TYPESCRIPT_SDK', 'JAVA_SDK',
                       'MCP_SERVER', 'TEST_SUITE', 'FINDINGS_MD', 'OPENAPI_SPEC', 'ZIP_BUNDLE',
                       'ATTESTATION_BUNDLE', 'CI_WORKFLOW')),
    s3_key        TEXT NOT NULL,
    version_tag   TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_generated_artifacts_run_id ON generated_artifacts (run_id);

-- ---------------------------------------------------------------------------
-- sandbox_credentials  (encrypted at rest — never returned by the API)
-- ---------------------------------------------------------------------------
CREATE TABLE sandbox_credentials (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id         UUID NOT NULL REFERENCES vendors (id) ON DELETE CASCADE,
    encrypted_payload BYTEA NOT NULL,
    kms_key_id        TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at      TIMESTAMPTZ
);
CREATE INDEX idx_sandbox_credentials_vendor_id ON sandbox_credentials (vendor_id);

-- ---------------------------------------------------------------------------
-- calibration_samples  (novel — predicted vs actual match, for reliability curve)
-- ---------------------------------------------------------------------------
CREATE TABLE calibration_samples (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id      UUID REFERENCES runs (id) ON DELETE CASCADE,
    endpoint_id UUID REFERENCES endpoints (id) ON DELETE CASCADE,
    predicted   DOUBLE PRECISION NOT NULL,   -- raw confidence in [0,1]
    actual      DOUBLE PRECISION NOT NULL,   -- observed outcome in [0,1]
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_calibration_samples_run_id ON calibration_samples (run_id);

-- ---------------------------------------------------------------------------
-- calibration_models  (novel — fitted isotonic map; one active at a time)
-- ---------------------------------------------------------------------------
CREATE TABLE calibration_models (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fitted_params JSONB NOT NULL,            -- PAV breakpoints
    n_samples     INT NOT NULL,
    active        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- attestations  (novel — signed, replayable proof bundle per finding)
-- ---------------------------------------------------------------------------
CREATE TABLE attestations (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    finding_id UUID NOT NULL REFERENCES findings (id) ON DELETE CASCADE,
    manifest   JSONB NOT NULL,              -- sha256 of each part + metadata
    signature  TEXT NOT NULL,               -- Ed25519 over the manifest
    pubkey     TEXT NOT NULL,
    s3_key     TEXT,                         -- the zipped bundle
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_attestations_finding_id ON attestations (finding_id);

-- ---------------------------------------------------------------------------
-- api_tokens  (scripting access)
-- ---------------------------------------------------------------------------
CREATE TABLE api_tokens (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash   TEXT NOT NULL UNIQUE,
    name         TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ
);

-- ---------------------------------------------------------------------------
-- Circular foreign keys (added now that both sides exist)
-- ---------------------------------------------------------------------------
ALTER TABLE vendors
    ADD CONSTRAINT fk_vendors_last_run FOREIGN KEY (last_run_id)
    REFERENCES runs (id) ON DELETE SET NULL;

ALTER TABLE findings
    ADD CONSTRAINT fk_findings_public FOREIGN KEY (public_finding_id)
    REFERENCES public_findings (id) ON DELETE SET NULL;
