# Design — Verifying Integration Compiler

> Status: approved design, pre-build · Date: 2026-06-14 · Builder: Sathwik
> Source spec: `verifying-integration-compiler-spec.md` (the long one). This doc is the
> shorter "how we're actually building it" companion. Read this first.

Working name is a placeholder. The brand lives in one config value (`APP_NAME`); the code
package is the neutral id `vic` (Verifying Integration Compiler) so a rename never touches code.

---

## 1. What it is (plain)

You give it two things: a link to an API's documentation, and a test API key.
It reads the docs, then **actually calls the real API** to check whether the docs are true.
It records every mismatch ("docs say `amount` is a number, it's actually a string"), then
generates working code from what's *actually* true — SDKs, an MCP server, tests, and a report.

The one-sentence pitch: **every other tool trusts the docs; this one verifies them against
the live API.**

## 2. The five jobs

1. **Crawl** — read the vendor's documentation site.
2. **Infer** — turn docs into a draft OpenAPI 3.1 spec, with a confidence score per endpoint.
3. **Probe** — call the real API with the user's sandbox key; watch what actually happens.
4. **Verify** — compare docs vs reality; record each mismatch as a *finding*.
5. **Emit** — generate SDKs (Python / TS / Java), an MCP server, a test suite, a findings
   report, and the final verified spec. Re-crawl on a schedule and report drift.

## 3. Architecture — two planes

We split along the spec's own component lines. **Control plane** = the parts Spring is best at.
**Compute plane** = the parts Python's ecosystem is best at. They never call each other
directly; they talk through two contracts only: the **database schema** and a **job queue**.

```
            ┌─────────────────────────────────────────────────────────┐
            │  CONTROL PLANE — app-api (Spring Boot, Java 21)          │
            │  REST API · JWT auth · CRUD · credential encryption ·    │
            │  cost-estimate/confirm · Quartz scheduler · SSE progress │
            │  · public-index API (+ pgvector search) · artifact URLs  │
            └───────┬─────────────────────────────────────┬───────────┘
                    │ enqueue jobs                         │ read/write
                    ▼                                      ▼
            ┌───────────────┐                  ┌───────────────────────┐
            │  Job queue    │◀────consume──────│  Postgres + pgvector  │
            │ (Redis Stream │                  │   (schema = contract, │
            │  → SQS later) │                  │    owned by Flyway)   │
            └───────┬───────┘                  └───────────▲───────────┘
                    │ consume                              │ read/write
                    ▼                                      │
            ┌─────────────────────────────────────────────┴───────────┐
            │  COMPUTE PLANE — engine (Python 3.12)                    │
            │  worker → RunOrchestrator: crawl → infer → probe →       │
            │  verify → emit. Decrypts creds in-process. Calls Gemini. │
            │  Writes documents/specs/probes/findings/artifacts.       │
            └───────────────────────┬─────────────────────────────────┘
                                     ▼
                       ┌──────────────────────────┐
                       │  Blob store (MinIO → S3)  │
                       │  HTML, screenshots,       │
                       │  artifacts, attestations  │
                       └──────────────────────────┘
```

**Who owns what**

| Concern | Plane | Notes |
|---|---|---|
| All external HTTP, auth, validation | Spring Boot | nothing else faces the internet |
| User/vendor/run CRUD, credential storage | Spring Boot | encrypts creds on write |
| Run cost estimate + confirm gate | Spring Boot | quotes a ceiling from config |
| Scheduler (per-vendor cron) | Spring Boot | Quartz → enqueues rerun jobs |
| Live run progress to the browser | Spring Boot | SSE, read from DB |
| Public findings API + semantic search | Spring Boot | native pgvector query |
| Crawl / infer / probe / verify / emit | Python engine | the whole pipeline |
| LLM + embedding calls | Python engine | Gemini only; Java never calls an LLM |
| Credential **decryption** at probe time | Python engine | in-memory only, per §10 of spec |
| All four novel features | Python engine | see §6 |

**Why this split and not pure Spring Boot:** the moat features (Playwright crawl, FastMCP
server emission, OpenAPI codegen, LLM structured output, embeddings, calibration math) are
Python-native. Forcing them into Java would make the artifact worse. Spring Boot earns its
place on the half it's genuinely best at.

## 4. The two contracts (the only coupling)

1. **Database schema** — single source of truth, owned by **Flyway** (in app-api). Python
   uses SQLAlchemy models hand-mapped to that schema; a test asserts the Python models match
   the live DB so the two never drift.
2. **Job messages** — small versioned JSON envelopes on the queue. Job types:
   `RUN_PIPELINE`, `REPROBE_ENDPOINT`, `PUBLISH_FINDING`, `SCHEDULED_RERUN`.
   Schemas live in `contracts/jobs/`.

A third shared convention: the **credential envelope format** (AES-256-GCM, per-user data key
wrapped by a master key) so both planes can encrypt (Java) and decrypt (Python) the same blob.

## 5. Tech stack

| Layer | Choice |
|---|---|
| Control plane | Java 21, Spring Boot 3.3, Maven |
| — web/auth | Spring Web (MVC), SSE; Spring Security + JWT (access/refresh); Argon2 hashing |
| — persistence | Spring Data JPA / Hibernate; Flyway migrations; pgvector via native SQL |
| — scheduling | Quartz (`spring-boot-starter-quartz`) |
| Compute plane | Python 3.12, uv, ruff |
| — crawler | Playwright (Chromium) + httpx; `robotparser` |
| — pipeline | async SQLAlchemy 2.0, Pydantic v2 |
| — LLM | Gemini (`gemini-2.5-pro` smart / `gemini-2.5-flash` fast), pluggable; fake client for tests |
| — embeddings | `gemini-embedding-001` @ 1536 dims, pluggable; fake for tests |
| — emit | `datamodel-code-generator` (Py), `openapi-typescript` (TS), FastMCP (MCP) |
| Shared infra | Postgres 16 + pgvector · Redis (Streams) · MinIO (S3-compatible) |
| Local default → cloud | MinIO→S3 · Redis→SQS · local-envelope→KMS · all behind interfaces |
| Tests | JUnit 5 + Testcontainers (Java); pytest + Testcontainers + respx (Python) |
| Run | `docker-compose up` — Postgres, Redis, MinIO, app-api, engine-worker |

**Runs with zero AWS.** Every cloud touchpoint is an interface with a local default. MinIO
speaks S3, so the *same* storage adapter works locally and in prod.

## 6. Novel features (the four we're adding to the spec)

1. **Trustless attestation bundles + replay cassettes.** Every probe is recorded as a
   sanitized, replayable *cassette* (request + response + the assertion that proves the
   point). Each finding ships an Ed25519-**signed bundle** anyone can re-run to confirm the
   finding *without credentials*. A small CLI verifies a bundle. → public corpus becomes
   "run it yourself," not "trust us."
2. **Adversarial finding verification.** Before a finding is recorded, fan out N independent
   LLM checks prompted to *refute* it. Only findings that survive are kept. Kills hallucinated
   findings (the #1 risk).
3. **Semantic diff → breaking-change → auto-SemVer → CI tripwire.** Compare runs, classify
   each change as breaking/non-breaking, compute the SDK's semver bump, and emit a GitHub
   Action that fails the *consumer's* build when the vendor drifts.
4. **Calibrated confidence.** Make the per-endpoint confidence score statistically honest:
   track predicted-vs-actual match rate, fit isotonic regression (hand-rolled PAV, no heavy
   dependency), expose a reliability curve.

Plus one piece of plain hygiene built in regardless: a **Budget governor** — a hard
dollar/probe ceiling that every LLM and probe call charges against; on exceed, the run stops
cleanly and is marked partial.

## 7. The run pipeline (state machine)

`PENDING_CONFIRM → CRAWLING → INFERRING → PROBING → VERIFYING → EMITTING → COMPLETED`
(plus `FAILED`, `CANCELLED`). The `RunOrchestrator` (Python) drives it, **persisting state
after every stage** so a crashed run resumes. The worker pulls a `RUN_PIPELINE` job and runs
the stages. Cancellation and budget are checked between stages and inside the probe loop.
Spring Boot reads run status/progress from the DB and streams it to the browser over SSE.

## 8. Data model

Base tables are in the source spec §6 (`users`, `vendors`, `documents`, `endpoints`,
`endpoint_evidence`, `inferred_specs`, `runs`, `probe_results`, `findings`, `public_findings`,
`drift_events`, `generated_artifacts`, `sandbox_credentials`). Our additions for the novel
features:

| Table / column | Why |
|---|---|
| `probe_results.cassette_s3_key`, `.sanitized` | replay cassettes |
| `findings.adversarial_votes` (jsonb), `.confirmed` (bool), `.attestation_s3_key` | adversarial verify + attestation |
| `public_findings.attestation_s3_key`, `.attestation_signature`, `.attestation_pubkey` | trustless publish |
| `drift_events.breaking` (bool), `.semver_impact` (enum) | semantic diff |
| `calibration_samples` (predicted, actual, run_id, endpoint_id, created_at) | calibration data |
| `calibration_models` (fitted_params jsonb, n_samples, active) | fitted isotonic map |
| `attestations` (finding_id, manifest jsonb, signature, pubkey, s3_key) | signed bundles |
| `api_tokens` (user_id, token_hash, name, created_at) | scripting access |
| `generated_artifacts.artifact_type` += `ATTESTATION_BUNDLE`, `CI_WORKFLOW`, `JAVA_SDK` | new artifacts |

## 9. Build order (backend only; frontend is a separate pass after a pause)

Each phase is shippable and test-first. Done-bar in parentheses.

- **P0 — Foundations & contracts.** Monorepo, docker-compose, Flyway schema V1, job schemas,
  envelope spec, both service skeletons, Python adapters + Budget governor, schema-parity test.
  (`docker-compose up` → both healthy; a ping job flows Java → Redis → Python → DB.)
- **P1 — Auth & core API (Java).** Signup/login (Argon2), JWT, `/me`, API tokens, row-level
  scoping, vendors CRUD, credential encryption, endpoints list/patch. (Auth + CRUD tested.)
- **P2 — Crawler (Python).** Playwright, robots, multi-pass, provenance to MinIO, structural
  diff, `CRAWL_BLOCKED` + HAR fallback. (Crawls a local fixture doc site; snapshots stored.)
- **P3 — Inference (Python).** Segmentation, dedup/merge with conflict tracking, normalize to
  OpenAPI 3.1, confidence pre-grade, evidence chain. (Fixture docs → draft spec + evidence.)
- **P4 — Probe (Python).** Safety classify, param synthesis, executor (allowlist/TLS/throttle),
  outcome classify, bounded exploration, cleanup, audit chain, **cassettes**, safety rails,
  budget. (Probes a local fake vendor; cassettes recorded.)
- **P5 — Verify & calibrate (Python).** Calibrator, finding generation, **adversarial
  verification**, **calibration/isotonic**, spec finalize with `x-veritas-*`. (Findings with
  evidence + calibrated confidence.)
- **P6 — Emit (Python).** Python/TS/Java SDKs, findings-aware MCP server, generated tests +
  **CI tripwire**, findings.md, openapi.yaml, **attestation bundles** + Ed25519 + CLI verifier,
  zip bundler. (Generated artifacts import/parse in tests.)
- **P7 — Diff, scheduler, drift.** Semantic diff + semver (Python), Quartz scheduler (Java)
  per-vendor cron, drift events with breaking classification, webhook/email notify. (A second
  run produces drift events with correct semver impact.)
- **P8 — Public index + orchestration finalize.** Promote-to-public flow (Java endpoint →
  publish job → Python redaction + LLM moderation + embedding + attestation), public API +
  pgvector search + leaderboard + per-vendor RSS, indexer aggregates, full RunOrchestrator
  wiring, SSE progress, cancel, cost-confirm. **End-to-end pipeline test** against the fake
  vendor with the fake LLM.
- **→ PAUSE. Brief Sathwik; collect UI components/design for the frontend.**

## 10. Testing

- **Determinism by default.** Tests use a `FakeLLMClient` and `FakeEmbeddingClient` (scripted,
  seeded). No network, no live keys in CI.
- **Probe tests** hit a **local fake vendor API** (a small FastAPI app) whose docs are
  deliberately wrong, so findings are produced predictably — this is also the demo fixture.
- **Java**: JUnit 5, MockMvc, Spring Security test, Testcontainers (Postgres/Redis/MinIO),
  Flyway runs in tests.
- **Python**: pytest + pytest-asyncio, respx for probe HTTP, Testcontainers for infra.
- **End-to-end** (P8): compose up everything, register the fake vendor, run the pipeline,
  assert artifacts + findings.

## 11. Key decisions (and why)

| Decision | Why |
|---|---|
| Polyglot, not pure Spring Boot | Moat features are Python-native; Spring fights the ecosystem otherwise |
| Polyglot, not pure Python | Dual-stack + distributed-systems signal; Spring owns what it's best at |
| Queue + DB as the only coupling | Clean service boundary; either side scales/deploys alone |
| Flyway owns the schema | One source of truth; Python maps to it, parity-tested |
| Gemini, pluggable | User's available key; fake client keeps tests offline and free |
| MinIO local = S3 | One storage adapter for local and prod |
| Brand in config, package = `vic` | Rename later without touching code |
| Sandbox-only, destructive quarantined | Safety; never auto-probe anything that writes/charges/deletes |

## 12. Out of scope (carried from spec §15)

Production credentials, destructive auto-probing, vendor-side sales, model-agnosticism beyond
the pluggable client, mobile, real-time collaborative finding editing.

## 13. To confirm before/within each phase (not assumed)

- P0: Maven vs Gradle (defaulting **Maven** for readability — flag if you prefer Gradle).
- P2: crawl politeness defaults (depth 4, 1 rps) — fine to start, tune later.
- P6: which SDK targets ship in V1 (defaulting Python + TS + Java).
- P8: public-index moderation strictness (defaulting LLM pre-filter + redaction, per spec).

Anything here marked "defaulting" is a reversible call — raise it and I'll change it.
