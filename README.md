# Verifying Integration Compiler

*(working name — placeholder)*

**Every spec→SDK tool trusts the docs. This one verifies them against the live API.**

You give it a link to an API's documentation and a sandbox key. It reads the docs, **calls the
real API to check whether the docs are true**, records every mismatch as a *finding*, and
generates working code — SDKs, an MCP server, tests, and a report — from what's *actually* true.

> Example: Stripe's docs say `/charges` returns `amount` as a number. The tool calls it, sees a
> *string*, records the finding, and the generated SDK types it correctly — so your code doesn't
> break in production.

---

## What it does (five jobs)

1. **Crawl** the vendor's documentation site (Playwright; provenance stored).
2. **Infer** a draft OpenAPI 3.1 spec with a confidence score per endpoint.
3. **Probe** the live API with your sandbox key and watch real behavior.
4. **Verify** docs vs reality; record each mismatch as a finding with an evidence chain.
5. **Emit** typed SDKs (Python / TypeScript / Java), an MCP server, a test suite, a findings
   report, and the final verified spec. Re-crawl on a schedule; report drift.

## Architecture

Two planes, coupled only through a Postgres schema and a job queue — never direct calls.

```
 Spring Boot (Java 21)  ──enqueue──▶  Redis Streams  ──consume──▶  Python engine
 control plane                         (→ SQS later)               compute plane
 REST · JWT auth · CRUD ·                                          crawl → infer → probe
 credential encryption ·              Postgres + pgvector          → verify → emit
 Quartz scheduler · SSE ·             (schema = contract,          decrypts creds in-process
 public API + search                  owned by Flyway)             calls Gemini · novel features
                                                                          │
                                              MinIO (→ S3): HTML, screenshots, artifacts, attestations
```

- **Spring Boot** owns what Spring is best at: REST, security, persistence, scheduling.
- **Python** owns what its ecosystem is best at: browser crawl, LLM, codegen, MCP, the math.
- **Local-first:** `docker compose up` runs the whole thing with zero AWS. Every cloud
  touchpoint is an interface with a local default (MinIO→S3, Redis→SQS, local-envelope→KMS).

## What makes it different

| Tool | Docs→spec | Live verification | Findings corpus |
|---|:--:|:--:|:--:|
| Stainless / Speakeasy / Fern / APIMatic | — (needs a spec) | — | — |
| OpenAPI Generator | — (needs a spec) | — | — |
| SpeCrawler / RESTSpecIT / IBM Doc2Spec | ✓ | — | — |
| **This** | ✓ | **✓** | **✓** |

Four additions beyond a plain verifier:

- **Trustless attestation bundles** — every finding ships a signed, sanitized, replayable
  bundle anyone can re-run to confirm it *without credentials*.
- **Adversarial finding verification** — N independent LLM skeptics try to refute each finding;
  only survivors are recorded. Kills hallucinations.
- **Semantic diff → breaking-change → auto-SemVer → CI tripwire** — a GitHub Action that fails
  the *consumer's* build when a vendor drifts.
- **Calibrated confidence** — the per-endpoint score is statistically calibrated (isotonic
  regression), with a reliability curve.

## Quickstart

```bash
cp .env.example .env        # dev defaults work out of the box
docker compose up --build   # postgres+pgvector, redis, minio, app-api, engine
```

- API health: <http://localhost:8080/health> · Engine health: <http://localhost:8000/health>
- For live (non-fake) runs, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` in `.env`.

## Credential handling (read this)

You provide **sandbox** credentials only. They're encrypted with envelope encryption
(AES-256-GCM, per-credential data key wrapped by a master key — see `contracts/envelope.md`),
decrypted only in-memory inside the probe worker, never logged, never returned by the API.
Probes hit allow-listed sandbox hosts only; destructive endpoints are never auto-probed.

## Status

Under active construction. Backend phases P0–P8 (foundations → public index), then the web
dashboard. See `docs/superpowers/` for the design and plan.

## Docs

- `docs/superpowers/specs/2026-06-14-verifying-integration-compiler-design.md` — the design.
- `verifying-integration-compiler-spec.md` — the long-form spec.
- `contracts/` — the schema, job, and envelope contracts between the two planes.

## License

MIT. Personal project, no SLA, PRs welcome.
