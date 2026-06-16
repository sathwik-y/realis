# Operations

## Prerequisites

- Docker Desktop (the integration tests and the local stack need it).
- For working on a single plane outside Docker: JDK 21 + Maven (app-api), Python 3.12 + a venv
  (engine).

## Run the stack

```
cp .env.example .env        # dev defaults work out of the box
docker compose up --build
```

Services and ports:

| Service | Port | Notes |
|---|---|---|
| app-api | 8080 | control plane; `GET /health` |
| engine | 8000 | compute plane; `GET /health` |
| postgres (pgvector) | 5432 | the shared schema |
| redis | 6379 | the `vic:jobs` queue |
| minio | 9000 / 9001 | S3-compatible blobs / console |

A one-shot `createbuckets` container makes the artifact bucket on first boot.

## Configuration

The user-facing settings live in `.env` (copied from `.env.example`). docker-compose maps them into
each service with the prefixes the apps expect.

| Variable | Purpose |
|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Database |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` / `S3_BUCKET` | Object storage (MinIO locally) |
| `MASTER_KEY` | base64 of 32 bytes — wraps every encrypted secret. Regenerate for anything real |
| `JWT_SECRET` | base64 of 48 bytes — signs access/refresh tokens |
| `APP_NAME` | Branding string returned by `/health` and `/me` |
| `LLM_PROVIDER` | `fake` (default) or `gemini` for the fallback path |
| `GEMINI_API_KEYS` | Comma-separated Gemini keys for the fallback path (rotated; free tier is 5 req/min) |
| `LLM_MODEL_SMART` / `LLM_MODEL_FAST` | Fallback Gemini models |
| `ANTHROPIC_MODEL_*` / `OPENAI_MODEL_*` | Defaults for BYO Anthropic/OpenAI keys |
| `EMBEDDING_PROVIDER` / `EMBEDDING_DIM` | Embeddings (`fake` by default, dim 1536) |

Per-user LLM keys added in the dashboard take precedence over the `.env` fallback — see
[engine.md](engine.md#llm-providers). For live runs without the dashboard, set `LLM_PROVIDER=gemini`
and `GEMINI_API_KEYS`.

## A real run from the CLI

With the stack up and keys in `.env`, from the repo root:

```
engine/.venv/Scripts/python engine/scripts/real_run.py [name] [docs_url] [base_url]
```

Defaults to JSONPlaceholder. It seeds a vendor + run, drives the full pipeline against the live API,
and prints a summary (endpoints, probes, artifacts, findings).

## Testing

Both suites use Testcontainers, so Docker must be running.

```
# engine — unit + integration, then lint
engine/.venv/Scripts/python -m pytest engine/tests
engine/.venv/Scripts/python -m ruff check engine/src engine/tests

# app-api — unit + integration (MockMvc + Testcontainers Postgres)
cd app-api && mvn verify
```

The schema-parity test (`engine/tests/integration/test_schema_parity.py`) is the cross-plane guard:
it fails if the SQLAlchemy models and the Flyway schema drift.

## Conventions

- Commit granularly, one logical change per commit. Author as the project's personal git identity.
  No AI co-author trailer, no backdating.
- Latest dependency versions; TDD; ruff-clean (engine) and `mvn verify` green (app-api) before push.

## Local gotchas

- Docker Desktop must be started before `docker compose up` or the tests.
- Restarting the **engine** container interrupts any in-flight run (the job is mid-flight in that
  process). Restarting **app-api** is safe — the engine keeps processing; the dashboard's SSE
  reconnects.
- The web dashboard is a separate repository (Next.js); this repo is the backend only.
