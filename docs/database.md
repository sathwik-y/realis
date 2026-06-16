# Database

One Postgres database (with the `pgvector` extension) is the contract between the two planes. The
control plane owns the schema through Flyway; the engine maps onto it read/write with SQLAlchemy.

## Ownership and the parity guard

- **Migrations** live in `app-api/src/main/resources/db/migration/` and run on app-api startup:
  - `V1__init.sql` — the initial schema.
  - `V2__user_llm_key.sql` — the original single per-user LLM key column (superseded by V3).
  - `V3__user_llm_keys.sql` — the `user_llm_keys` table; drops the single-key column.
- **Engine models** (`engine/src/vic/db/models.py`) mirror the columns exactly. They never run DDL.
- **Drift guard** — `engine/tests/integration/test_schema_parity.py` builds a fresh database from the
  flattened `V*.sql`, then asserts every mapped table and column exists and that the table count
  matches. If a migration and a model disagree, the build fails.

## Tables (18)

**Identity & access**
- `users` — account, plan, created_at.
- `user_llm_keys` — named BYO LLM keys (provider, model, `key_encrypted`, masked `key_preview`,
  `is_active`). The active set is the engine's rotation pool.
- `api_tokens` — hashed `vic_` scripting tokens.

**Vendors & catalog**
- `vendors` — the target API (docs URL, sandbox/prod base URLs, auth type, `schedule_cron`,
  `last_run_id`).
- `documents` — crawled docs pages (content hash, blob keys, crawl pass).
- `endpoints` — the inferred + verified endpoint catalog (method, path, safety class, user policy,
  calibrated confidence, status).
- `endpoint_evidence` — provenance linking an endpoint to its source doc quote.

**Runs & pipeline**
- `runs` — a verification run (status, trigger, cost estimate/actual/breakdown, budget caps,
  progress, timestamps).
- `inferred_specs` — the draft OpenAPI spec produced during inference.
- `probe_results` — each live call (request/response, latency, outcome, hash-chained, cassette key).
- `generated_artifacts` — emitted SDKs / MCP server / tests / report (blob key, version tag).

**Findings & public index**
- `findings` — a docs-vs-reality mismatch with its evidence chain, adversarial votes, confirmed flag.
- `public_findings` — redacted, embedded (`vector(1536)`), upvotable public version.
- `drift_events` — change between runs (breaking flag, SemVer impact).
- `attestations` — signed, replayable bundles for findings.

**Calibration**
- `calibration_samples` — predicted vs actual confidence pairs.
- `calibration_models` — fitted isotonic models (one active).

**Credentials**
- `sandbox_credentials` — the vendor's sandbox credential, envelope-encrypted.

## Encryption

Secrets at rest (`sandbox_credentials.encrypted_payload`, `user_llm_keys.key_encrypted`) use envelope
encryption: a per-secret AES-256-GCM data key wrapped by the master key, with the owning user id as
AAD. The Java (`EnvelopeCrypto`) and Python (`LocalEnvelopeKeyManager`) implementations are
byte-compatible, so the control plane encrypts and the engine decrypts. Format in
[../contracts/envelope.md](../contracts/envelope.md).

## Vectors

`public_findings.embedding` is a `pgvector` column. Semantic search on `/public/findings?q=` embeds
the query via the engine's `/internal/embed` route and ranks by vector distance, with a keyword
fallback.
