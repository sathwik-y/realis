# P8 — Remaining work (execution-ready handoff)

> Everything else (P0–P7) is built and tested: 145 engine tests + Java tests green, lint clean,
> `test_pipeline_e2e` proves docs→infer→probe→verify→emit. P8 is the connective glue. Execute the
> three parts below in order; each is independently testable. Resume in a fresh session.

Key existing pieces to reuse:
- `engine/src/vic/runner/pipeline.py` — `Pipeline.run(...)` already wires infer→probe→verify→emit
  and returns `PipelineResult` (inferred, probe_results, verification, emission).
- `engine/src/vic/crawler/service.py` — `CrawlService.crawl(...)` → `CrawlResult` (documents).
- `engine/src/vic/db/models.py` — SQLAlchemy models for every table.
- `engine/src/vic/adapters/*` — blobstore, keymanager (decrypt creds), jobqueue, llm, embeddings.
- `app-api` run lifecycle stub: `dev.vic.run.Run` (entity) + `RunRepository`.

---

## Part A — Engine RUN_PIPELINE worker + persistence

**Goal:** the engine consumes a `RUN_PIPELINE` job, runs the full pipeline (crawl + `Pipeline.run`),
and persists every result to Postgres + blob, updating run status/cost/progress as it goes.

- [ ] `engine/src/vic/db/repositories.py` — async SQLAlchemy write helpers (one per concern):
  `RunRepo.set_status(run_id, status, **fields)`, `.set_progress(run_id, dict)`,
  `.add_cost(run_id, breakdown)`; `DocumentRepo.bulk_insert(docs)`;
  `EndpointRepo.upsert(vendor_id, endpoints)` (unique_key conflict → update status/confidence/safety);
  `EvidenceRepo.insert`; `InferredSpecRepo.insert(run_id, payload)`;
  `ProbeResultRepo.bulk_insert(records, endpoint_id_by_key)`;
  `FindingRepo.bulk_insert(findings, endpoint_id_by_key, public_finding_id=None)`;
  `ArtifactRepo.insert(run_id, type, s3_key, version_tag)`.
  Map engine `endpoint.key` → DB `endpoints.id` after upsert (return the map).
- [ ] `engine/src/vic/runner/orchestrator.py` — `RunOrchestrator`:
  - load `Run` + `Vendor` + `SandboxCredential` (decrypt via `KeyManager.decrypt(vendor.user_id, payload)`).
  - status CRAWLING → `CrawlService.crawl` → persist documents.
  - status INFERRING/PROBING/VERIFYING/EMITTING via `Pipeline.run(documents=...)`, persisting after each
    (inferred spec+endpoints+evidence; probe_results; findings+endpoint status/confidence; artifacts to blob
    under `artifacts/{run_id}/...` + `generated_artifacts` rows; zip → `artifacts/{run_id}/bundle.zip`).
  - charge `Budget(max_usd, max_probes)` from the run; on `BudgetExceeded` → status COMPLETED with partial flag.
  - persist `cost_actual_usd` + `cost_breakdown` from `budget.breakdown()`; persist calibration_samples.
  - on exception → status FAILED + `error`. status COMPLETED at the end.
- [ ] `engine/src/vic/jobs/run_pipeline.py` — `handle_run_pipeline(payload, settings)` → builds clients
  (`get_llm`, `get_embeddings`, `get_blobstore`, `get_keymanager`), constructs `RunOrchestrator`, runs it.
- [ ] Register in `engine/src/vic/app.py` `build_handlers`: `"RUN_PIPELINE": partial(handle_run_pipeline, settings=...)`,
  `"SCHEDULED_RERUN": ...` (creates a run row then drives it, or just enqueues a run).
- [ ] Test `engine/tests/integration/test_run_orchestrator.py` (Testcontainers PG + MinIO): seed a vendor+run,
  publish nothing — call the orchestrator directly with FakeLLM + a fixture-doc crawl (monkeypatch crawl to return
  fixture `CrawledDocument`s) + fake-vendor ASGITransport; assert run COMPLETED, findings rows written, artifacts in blob.

**Done-bar:** a seeded run, driven by the orchestrator, ends COMPLETED with findings + artifacts persisted.

## Part B — Java run REST API + SSE

**Goal:** the control surface the dashboard calls.

- [ ] Extend `dev.vic.run.Run` to the full column set (cost_estimate_usd, cost_actual_usd numeric;
  max_usd, max_probes; progress/cost_breakdown jsonb via `@JdbcTypeCode(SqlTypes.JSON)`; started/completed_at; error).
- [ ] Read-only entities + repos: `Finding` (findings table) + `FindingRepository.findByRunId`;
  `GeneratedArtifact` + repo `findByRunId`.
- [ ] `RunService`: `createRun(userId, vendorId, req)` → owned-vendor check, cost estimate from config ceiling,
  insert Run(PENDING_CONFIRM, MANUAL, cost_estimate, max_usd, max_probes); `confirm(userId, runId)` → set CRAWLING +
  `jobQueue.publish("RUN_PIPELINE", {run_id})`; `get`, `cancel` (set CANCELLED), `findings(runId)`, `artifacts(runId)`.
- [ ] `RunController`: `POST /vendors/{id}/runs`, `POST /runs/{runId}/confirm`, `GET /runs/{runId}`,
  `POST /runs/{runId}/cancel`, `GET /runs/{runId}/findings`, `GET /runs/{runId}/artifacts`,
  `POST /vendors/{id}/endpoints/{eid}/reprobe`.
- [ ] SSE `GET /runs/{runId}/events` (SseEmitter): poll `runs.status`/`progress` every ~1s, emit on change, complete on
  terminal status. (Simple poll-based SSE avoids extra infra.)
- [ ] DTOs: `CreateRunRequest(maxUsd?, maxProbes?)`, `RunResponse`, `FindingResponse`, `ArtifactResponse`.
- [ ] Test `RunFlowIT` (MockMvc + Testcontainers PG): create run → 201 PENDING_CONFIRM with estimate; confirm → status
  flips + a RUN_PIPELINE job lands on the stream (assert via a Redis Testcontainer or a stubbed JobQueue bean); cancel → CANCELLED.

**Done-bar:** create→confirm→status→cancel works; confirm enqueues RUN_PIPELINE; row-scoped.

## Part C — Public findings index

**Goal:** the moat surface.

- [ ] Engine `PUBLISH_FINDING` handler + `engine/src/vic/public/`:
  - `moderation.py` — `redact(text)` (strip emails/keys/tokens via regex) + `screen(llm, finding)` (LLM defamation
    check → allow/deny) — both deterministic-testable (FakeLLM).
  - `indexer.py` — on publish: redact, screen, `EmbeddingClient.embed`, build sanitized attestation from the finding's
    cassette, insert `public_findings` row (embedding + attestation_*). Handler wired in `app.py`.
- [ ] Java: `POST /findings/{id}/promote-to-public` (enqueue PUBLISH_FINDING), `/dispute`, `/dismiss`.
- [ ] Java public API (`/public/**`, already permitAll): `GET /public/findings` (+ `?q=` pgvector semantic search via
  native query `ORDER BY embedding <=> :qvec` — the query vector comes from the engine, so expose a small internal
  embed call or precompute; simplest: text filter + recency for v1, semantic search behind the engine),
  `GET /public/findings/{id}`, `GET /public/vendors`, `POST /public/findings/{id}/upvote` (rate-limited per IP),
  leaderboard (`/public/leaderboard` — top vendors by finding count), per-vendor RSS (`/public/vendors/{name}/rss`).
- [ ] `GET /public/findings/{id}/attestation` (download bundle) + `POST /attestations/verify` (reuse
  `vic.emit.attestation.verify_attestation_files` — call out to the engine or port the verify to Java).
- [ ] Tests: moderation/redaction unit (Python); promote→publish integration; public list/search MockMvc.

**Done-bar:** promote a finding → redacted+screened+embedded public_findings row with a verifiable attestation;
public list/search/upvote/RSS work.

---

## After P8 → frontend
Two Next.js apps (Tailwind + shadcn, dark default): the authenticated **dashboard** (vendors, run detail with live
SSE progress + streaming findings, endpoint detail, findings inbox, drift history, settings) and the public
**findings index**. Sathwik will provide UI components + design choices at that pause.
