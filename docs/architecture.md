# Architecture

Realis is split into two processes — a **control plane** and a **compute plane** — that share no
code and never call each other to do work. They communicate only through two channels: a Postgres
schema and a Redis Streams job queue. This keeps the LLM/browser/codegen work (slow, bursty, Python)
off the request path of the API (fast, transactional, Java).

```
                        ┌─────────────────────────────────────────────┐
   client / dashboard   │  control plane — app-api (Spring Boot 4.1)   │
   ───────────────────▶ │  REST · JWT/API-token auth · CRUD ·          │
                        │  credential encryption · rerun scheduler ·   │
                        │  SSE progress · public API + pgvector search │
                        └───────┬───────────────────────────┬─────────┘
                                │ enqueue job                │ read/write
                                ▼                            ▼
                       Redis Streams  ───────────▶   Postgres + pgvector
                       stream "vic:jobs"            (schema = the contract,
                       group "engine"                owned by Flyway)
                                │                            ▲
                                │ consume                    │ read/write
                                ▼                            │
                        ┌─────────────────────────────────────────────┐
                        │  compute plane — engine (Python 3.12)        │
                        │  crawl → infer → probe → verify → emit       │
                        │  decrypts sandbox creds in-process ·         │
                        │  calls the LLM · the four novel features     │
                        └───────────────────────┬─────────────────────┘
                                                 ▼
                              MinIO (→ S3): docs HTML, screenshots,
                              generated artifacts, attestation bundles
```

## The two planes

**Control plane (`app-api/`, Java 21, Spring Boot 4.1, package-by-feature `dev.vic.*`).**
Owns everything Spring is good at: REST, security, persistence, validation, scheduling. It never runs
the pipeline. When a user confirms a run it writes a row and enqueues a job. It also owns the schema
(Flyway migrations) and the public read API.

**Compute plane (`engine/`, Python 3.12, package `vic`).** A single process that serves a small HTTP
surface (health + three internal routes) and runs the queue consumer in its lifespan. It does the
crawl, LLM inference, live probing, verification, and code generation, writing results back to the
shared schema and blobs to MinIO.

## The coupling (and nothing else)

1. **Postgres schema** — the canonical contract. The Java side owns it through Flyway
   (`app-api/src/main/resources/db/migration/`). The Python side maps onto it with SQLAlchemy models
   that mirror the columns exactly; a parity test fails the build if they drift. See
   [database.md](database.md).
2. **Redis Streams queue** — stream `vic:jobs`, consumer group `engine`. The control plane publishes
   `{type, payload}` messages; the engine consumes them at-least-once. Job types: `RUN_PIPELINE`,
   `SCHEDULED_RERUN`, `PUBLISH_FINDING`, `PING`. Contract in [../contracts/jobs](../contracts/jobs).
3. **Three synchronous engine routes** — the only request-time calls from control to compute, for
   things the LLM-free control plane can't do itself: `POST /internal/embed` (pgvector search),
   `POST /internal/verify-attestation`, `POST /internal/presign` (artifact downloads).

## Lifecycle of a run

1. `POST /vendors/{id}/runs` — control plane writes a `runs` row as `PENDING_CONFIRM` with a cost
   ceiling (the estimate). Nothing runs yet.
2. `POST /runs/{id}/confirm` — status → `CRAWLING`, the vendor's `last_run_id` is set (so the UI can
   resume the run later), and a `RUN_PIPELINE` job is published.
3. The engine worker consumes the job and the `RunOrchestrator` drives the pipeline, advancing the
   run's status through `CRAWLING → INFERRING → PROBING → VERIFYING → EMITTING` and writing endpoints,
   probe results, findings, and artifacts as it goes.
4. The browser watches `GET /runs/{id}/events` — a poll-based SSE stream that re-reads the run's
   status from Postgres once a second and emits on change, completing on a terminal state
   (`COMPLETED`, `FAILED`, `CANCELLED`). A 4s client poll is the fallback.

Because progress lives in the `runs` row, a run survives navigation, logout, and a control-plane
restart — reopening the run page (or the vendor's "last run" card) resumes it.

## Scheduling

`RerunScheduler` (control plane) polls every 60s. For each vendor that has a `schedule_cron` set, if
the cron is due since the last run and no run is in flight, it publishes a `SCHEDULED_RERUN`. The
engine creates the run row and drives the same pipeline. Scheduling is opt-in per vendor.

## Distributed-systems notes

- **Delivery** — Redis Streams consumer groups give at-least-once delivery. Handlers are written to
  be safe to re-run (e.g. `PublishIndexer.publish` is idempotent on the source finding).
- **State machine** — a run only moves forward; terminal states reject further transitions
  (confirming twice, cancelling a finished run → 409).
- **Ownership** — every control-plane read/write is row-scoped to the authenticated user; a run is
  reachable only through a vendor the caller owns.
- **No extra infra for progress** — SSE is backed by Postgres polling, not a message bus.
- **Local-first** — every cloud touchpoint is an interface with a local default: MinIO for S3, Redis
  for SQS, a local-envelope key manager for KMS. `docker compose up` runs the whole system with no
  cloud account.
- **Credentials** — sandbox credentials and user LLM keys are envelope-encrypted (AES-256-GCM, a
  per-secret data key wrapped by the master key, AAD = the owning user id). The Java and Python
  implementations are byte-compatible, so the control plane encrypts and the engine decrypts.
  See [../contracts/envelope.md](../contracts/envelope.md).
