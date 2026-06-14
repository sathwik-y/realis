# Handoff prompt — Verifying Integration Compiler ("Veritas")

> Paste this into a fresh session to resume. Memory files at `~/.claude/projects/D--doctosdk/memory/`
> auto-load the same context.

---

Continue building the **Verifying Integration Compiler** at `D:/doctosdk` (placeholder brand "Veritas";
final name TBD — I want something cool, GenZ/anime/scifi, e.g. Honne/Kagami/Aletheia).

**What it is:** give it an API's docs URL + a sandbox key; it crawls the docs, infers an OpenAPI spec,
**probes the live API to check the docs are true**, records docs-vs-reality findings, and emits verified
SDKs (Python/TS/Java) + an MCP server + tests + a findings report. The moat = verifying docs against reality.

**Stack (locked, don't change):** polyglot — Spring Boot **4.1** (Java 21, `app-api/`, package-by-feature
`dev.vic.*`) control plane + Python 3.12 (`engine/`, package `vic`) compute plane. Coupled only via the
Postgres schema (Flyway, `app-api/src/main/resources/db/migration/V1__init.sql`) + a Redis Streams job
queue. Local-first: `docker compose up` (postgres+pgvector, redis, minio, app-api, engine). LLM = **Gemini**
(real keys already in `.env` as `GEMINI_API_KEYS`, comma-separated; **free tier = 5 req/min**, so the
client rotates keys + backs off; models = `gemini-2.5-flash`). Embeddings default fake.

**Status — P0–P7 fully built + tested (145 engine pytest + Java tests green, ruff clean, ~62 commits).
The full pipeline runs 100% end-to-end on REAL data:** `engine/scripts/real_run.py` ran live against
jsonplaceholder — real crawl → real Gemini (13 endpoints) → 9 real probes → verify → 9 artifacts persisted
to Postgres + MinIO, run COMPLETED, $0.0033, 0 findings (correct: clean API). `RunOrchestrator`
(`engine/src/vic/runner/orchestrator.py`) does crawl→pipeline→persist; the `RUN_PIPELINE` queue handler is
wired (`engine/src/vic/app.py`, `jobs/run_pipeline.py`) so runs are queue-triggerable.

**4 novel features built + tested:** Ed25519 trustless attestation bundles, adversarial finding
verification, semantic-diff→breaking-change→auto-SemVer, calibrated confidence (hand-rolled isotonic PAV).

**REMAINING WORK (finish in this order) — full detail in `docs/superpowers/plans/2026-06-14-p8-remaining.md`:**
1. **Java run REST API** (the HTTP "button"): `POST /vendors/{id}/runs` (cost estimate, PENDING_CONFIRM),
   `POST /runs/{id}/confirm` (enqueue `RUN_PIPELINE`), `GET /runs/{id}`, cancel, `GET /runs/{id}/findings`
   + `/artifacts`, and **SSE progress** (`GET /runs/{id}/events`). Extend the `dev.vic.run.Run` entity to
   full columns; add read-only `Finding`/`GeneratedArtifact` entities. Test with MockMvc + Testcontainers.
2. **Public findings index**: engine `PUBLISH_FINDING` handler + `vic/public/` (redact PII/secrets, LLM
   defamation screen, embed, build sanitized attestation, insert `public_findings`); Java
   `POST /findings/{id}/promote-to-public` + public API (`/public/findings` w/ pgvector search, `/public/vendors`,
   upvote, leaderboard, per-vendor RSS, attestation download + `POST /attestations/verify`).
3. **Live-finding demo run**: point a run at an API with real doc drift / one Gemini hasn't memorized, to
   watch the moat fire on real data (jsonplaceholder gives 0 findings because it's clean + well-known).
4. Then **frontend** (two Next.js apps, Tailwind + shadcn, dark default: authed dashboard + public index) —
   I'll provide UI components/design at that pause.

**Working rules (important):** commit granularly per logical unit; **NEVER add a Claude/AI co-author
signature**; **never backdate commits**; keep replies short/direct (spend tokens on code, not prose); use
the latest dep versions; TDD + ruff-clean throughout; use AskUserQuestion for any real decision.

**To run the real pipeline:** ensure `docker compose up -d` (stack), `.env` has `LLM_PROVIDER=gemini` +
keys, then from repo root: `engine/.venv/Scripts/python engine/scripts/real_run.py`.

Start by reading `docs/superpowers/plans/2026-06-14-p8-remaining.md`, then build Part 1 (Java run API).
