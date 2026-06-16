# Compute plane (engine)

Python 3.12, package `vic`, under `engine/`. One process (`vic/app.py`, FastAPI) does two things:

- serves a small HTTP surface — `GET /health`, `GET /ready`, and the three internal routes the
  control plane calls inline;
- runs the **queue consumer** in its lifespan (`vic/worker.py`), which dispatches jobs by type.

## Jobs

The handler registry is built in `vic/app.py`; handlers live in `vic/jobs/`.

| Type | Handler | What it does |
|---|---|---|
| `RUN_PIPELINE` | `handle_run_pipeline` | Resolve the run's LLM keys, build the pipeline, drive the run |
| `SCHEDULED_RERUN` | `handle_scheduled_rerun` | Create a `SCHEDULED` run row for a vendor, then run it |
| `PUBLISH_FINDING` | `handle_publish_finding` | Promote a confirmed private finding into the public index |
| `PING` | `handle_ping` | Liveness round-trip |

Delivery is at-least-once (Redis Streams consumer group), so handlers are safe to re-run.

## The pipeline

`RunOrchestrator` (`vic/runner/orchestrator.py`) drives a run and advances its status. `Pipeline`
(`vic/runner/pipeline.py`) wires the stage components: `llm`, `inference`, `verifier`, `emitter`,
`blobstore`.

| Stage | Status | Module | Output |
|---|---|---|---|
| Crawl | `CRAWLING` | `vic/crawler/` | Docs HTML + screenshots (Playwright), provenance, stored in MinIO |
| Infer | `INFERRING` | `vic/inference/` | Draft OpenAPI 3.1 + per-endpoint confidence, from the docs via the LLM |
| Probe | `PROBING` | `vic/probe/` | Real calls to the sandbox API; safety-classified; recorded as signed cassettes |
| Verify | `VERIFYING` | `vic/verify/` | Docs-vs-reality diff → findings, each adversarially checked |
| Emit | `EMITTING` | `vic/emit/` | Typed SDKs (Py/TS/Java), MCP server, tests, report, final spec |

Probing only hits allow-listed sandbox hosts and never auto-probes destructive endpoints
(`vic/probe/safety.py`). Sandbox credentials are decrypted in-process and never logged.

## LLM providers

`vic/adapters/llm/` abstracts the model behind `LLMClient.generate_json` (schema-validated JSON).

- **Providers** — Gemini, Anthropic, OpenAI, plus a `fake` client for tests. Each round-robins across
  its own keys and handles retries.
- **Bring-your-own-key** — a user pastes keys in the dashboard; the provider is auto-detected by
  prefix (`detect_provider`).
- **Rotation pool** — `PooledLLMClient` (`pool.py`) wraps one sub-client per *active* user key and
  round-robins every call across them, mixing providers, failing over on retryable errors. One model
  per key. Built per run from the owner's active keys (`resolve_user_llm_keys` in
  `jobs/run_pipeline.py`); with no user keys it falls back to the `.env` provider, then `fake`.

## Internal HTTP routes

Called synchronously by the control plane (it has no Python/ML stack of its own):

| Route | Purpose |
|---|---|
| `POST /internal/embed` | Embed text for pgvector semantic search |
| `POST /internal/verify-attestation` | Verify a finding's Ed25519 attestation bundle |
| `POST /internal/presign` | Presigned GET URL for an artifact in MinIO/S3 |

## The four novel features

- **Trustless attestation bundles** — every finding ships a signed, sanitized, replayable bundle
  (Ed25519) anyone can re-run to confirm it without credentials.
- **Adversarial finding verification** — N independent LLM skeptics try to refute each candidate
  finding (`vic/verify/adversarial.py`); only survivors are recorded. Kills hallucinations.
- **Semantic diff → breaking-change → auto-SemVer** — drift between runs is classified and mapped to
  a SemVer bump, suitable for a CI tripwire.
- **Calibrated confidence** — per-endpoint scores are statistically calibrated (isotonic regression /
  PAV), not raw model self-reports.

## Adapters

`vic/adapters/` holds the swappable cloud touchpoints, each with a local default:
`blobstore` (S3/MinIO), `jobqueue` (Redis Streams), `keymanager` (local-envelope / KMS),
`embeddings`, `llm`, `notifier` (webhook). Selected once in `vic/config.py`.

## Running the pipeline by hand

`engine/scripts/real_run.py [name] [docs_url] [base_url]` seeds a vendor + run and drives the real
pipeline against a live API (uses `.env` keys). Defaults to JSONPlaceholder. Run from the repo root
so `.env` loads. See [operations.md](operations.md).
