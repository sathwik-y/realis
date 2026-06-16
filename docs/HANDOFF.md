# Handoff — Realis

Resume context for the backend. Start with [the README](../README.md) and the docs index there;
this file is the "where things stand" snapshot.

## What it is

Give it an API's documentation URL and a sandbox key. Realis crawls the docs, infers an OpenAPI 3.1
spec, **probes the live API to check whether the docs are true**, records docs-vs-reality findings
with evidence, and emits verified SDKs (Python/TS/Java) + an MCP server + tests + a report. The moat
is verifying docs against reality, plus four features beyond a plain verifier (attestation bundles,
adversarial verification, semantic-diff→SemVer, calibrated confidence).

Name: **Realis** (locked). The `APP_NAME` env default is still the placeholder "Veritas".

## Stack (locked)

Polyglot, two planes coupled only by a Postgres schema + a Redis Streams queue:

- **Control plane** — `app-api/`, Spring Boot 4.1, Java 21, package-by-feature `dev.vic.*`. Owns the
  schema (Flyway).
- **Compute plane** — `engine/`, Python 3.12, package `vic`. Consumes jobs, runs the pipeline.

Local-first: `docker compose up` brings up postgres+pgvector, redis, minio, app-api, engine — no
cloud account. See [architecture.md](architecture.md).

## Status

Backend is **complete and tested end-to-end**:

- engine: 175 pytest passing, ruff clean.
- app-api: 32 tests passing (unit + Testcontainers IT), `mvn verify` green.
- The full pipeline runs live (crawl → Gemini → probe → verify → emit, persisted to Postgres + MinIO).
- Multi-key, multi-provider LLM rotation pool shipped (named keys, active set rotates; one model per
  key). BYO keys managed from the dashboard.
- Runs are resumable: a vendor records its `last_run_id`, so the dashboard reopens an in-flight or
  past run after navigation or re-login.

The **web dashboard** is built and lives in a separate repo (Next.js). This repo is the backend.

Repos (personal account `sathwik-y`): backend `github.com/sathwik-y/realis`, frontend
`github.com/sathwik-y/realis-fe`. Both on `main`.

## Where things are

- REST surface: [api.md](api.md)
- Engine internals, pipeline, LLM pool, novel features: [engine.md](engine.md)
- Schema and migrations: [database.md](database.md)
- Running, config, testing: [operations.md](operations.md)
- Cross-plane contracts: [../contracts/](../contracts/)
- Design specs: [superpowers/specs/](superpowers/specs/)

## Working rules

Commit granularly (one logical change per commit), author as the personal git identity, no AI
co-author trailer, no backdating. Latest deps. TDD; ruff-clean and `mvn verify` green before pushing.

## Resume a real run

Stack up + `.env` keys set, then from the repo root:
`engine/.venv/Scripts/python engine/scripts/real_run.py [name] [docs_url] [base_url]`.
