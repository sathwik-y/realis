# Realis

Every spec-to-SDK tool trusts the documentation. Realis verifies it against the live API.

You give it a documentation URL and a sandbox key. Realis crawls the docs, infers an OpenAPI 3.1
spec, probes the real API to check whether the docs are true, records each docs-vs-reality
mismatch as a *finding* with an evidence chain, and generates working code — typed SDKs, an MCP
server, tests, and a report — from what is actually true.

> Example: the docs say `GET /charges` returns `amount` as a number. Realis calls it, sees a
> string, records the finding, and the generated SDK types it correctly.

## Architecture

Two planes, coupled only through a Postgres schema and a job queue. Neither calls the other to do
work.

```
 Spring Boot (Java 21)        Redis Streams        Python engine (3.12)
 control plane        ──job──▶  vic:jobs   ──────▶  compute plane
 app-api/                                            engine/
 REST · JWT · CRUD ·          Postgres + pgvector   crawl → infer → probe
 credential encryption ·      (schema = contract,    → verify → emit
 rerun scheduler · SSE ·      owned by Flyway)       decrypts creds in-process
 public API + search                                 calls the LLM · novel features
                              MinIO (→ S3): HTML, screenshots, artifacts, attestations
```

- **Control plane** (`app-api/`) owns REST, security, persistence, scheduling. It enqueues jobs;
  it never runs the pipeline itself.
- **Compute plane** (`engine/`) consumes jobs and does the crawl, LLM work, probing, verification,
  and code generation, writing results back to the shared schema.
- Three synchronous engine routes exist for things the LLM-free control plane needs inline:
  embeddings, attestation verification, and presigned URLs.

Full detail in [docs/architecture.md](docs/architecture.md).

## Quickstart

```
cp .env.example .env        # dev defaults work out of the box
docker compose up --build   # postgres+pgvector, redis, minio, app-api, engine
```

- Control plane health: <http://localhost:8080/health>
- Engine health: <http://localhost:8000/health>

For live (non-fake) runs, set `LLM_PROVIDER=gemini` and a key in `.env`, or add keys per user from
the dashboard. See [docs/operations.md](docs/operations.md).

## Repository layout

| Path | What it is |
|---|---|
| `app-api/` | Control plane — Spring Boot 4.1, Java 21, package-by-feature `dev.vic.*` |
| `engine/` | Compute plane — Python 3.12, package `vic` |
| `contracts/` | Canonical cross-plane contracts (schema, job queue, envelope, blob layout) |
| `docs/` | Architecture, API reference, engine internals, database, operations |
| `deploy/` | Dockerfiles for both planes |
| `docker-compose.yml` | The full local stack |

## Documentation

| Document | Covers |
|---|---|
| [docs/architecture.md](docs/architecture.md) | The two planes, the coupling, a run's lifecycle, distributed-systems concerns |
| [docs/api.md](docs/api.md) | The control-plane REST API |
| [docs/engine.md](docs/engine.md) | The compute plane, the pipeline, the LLM pool, the novel features |
| [docs/database.md](docs/database.md) | The schema and Flyway migrations |
| [docs/operations.md](docs/operations.md) | Running, configuration, and testing |
| [contracts/](contracts/) | The contracts the two planes agree on |

## Credentials

You provide **sandbox** credentials only. They are encrypted with envelope encryption (AES-256-GCM,
a per-credential data key wrapped by a master key — see [contracts/envelope.md](contracts/envelope.md)),
decrypted only in memory inside the probe worker, never logged, never returned by the API. Probes hit
allow-listed sandbox hosts only; destructive endpoints are never auto-probed.
