# Verifying Integration Compiler — Full Implementation Spec

> **Working name:** TBD (placeholder: `Veritas`)
> **Status:** Spec, pre-build
> **Builder:** Sathwik Yellapragada
> **Scope:** Full implementation, no V1/V2 split. You divide into versions later.
> **Architectural style:** Detailed but architectural. Every component, every flow, every data shape, every external dependency, every guardrail. Class-level structure deferred to Claude Code.

---

## 1. What this is

A system that takes any API's documentation URL and a sandbox credential, then produces a **verified** SDK + MCP server + test suite + findings report. "Verified" means every endpoint's actual behavior has been observed against a live sandbox, with deviations from documentation explicitly recorded.

The system performs five jobs end-to-end:

1. **Crawl** the vendor's documentation site, extracting endpoints, parameters, request/response schemas, auth flows.
2. **Infer** an initial OpenAPI 3.1 spec with per-endpoint confidence grades.
3. **Probe** every endpoint against the user's sandbox credentials, observing real behavior, exploring deviations where documentation appears wrong.
4. **Verify** spec against probe results, downgrade or upgrade confidence, record findings where reality differs from docs.
5. **Emit** typed SDK (Python + TypeScript), MCP server, test suite, and a human-readable Findings report. Re-crawl on schedule; diff against prior runs; surface drift.

This is the differentiator vs. every existing spec→SDK tool (Stainless, Speakeasy, Fern, APIMatic, OpenAPI Generator): they assume the spec is correct. This system *makes the spec correct*.

It's the differentiator vs. existing docs→spec academic work (SpeCrawler, RESTSpecIT, IBM Doc2Spec): they stop at inference. This system *verifies the inference against ground truth*.

## 2. What this is NOT

- Not a generic web scraper with an LLM bolted on. The verification loop is the product.
- Not a clone of Stainless/Speakeasy. Those need a spec; we *produce* one.
- Not a paid SaaS at V1 launch. Open-source. Hosted version of the platform is a future revenue surface, not the initial deliverable.
- Not a replacement for vendor docs. It's an attestation layer on top of them.
- Not selling to API vendors. Sells to API *consumers* (integration developers, agencies, builders). Konfig died trying the vendor-side; we will not repeat that.
- Not handling destructive endpoint testing without explicit user opt-in per endpoint. Default: GET + safe-read-only.

## 3. Wedge — what makes this defensible

Five things the existing world doesn't offer in combination:

1. **Docs → spec inference** (vs. spec→spec tools requiring an existing OpenAPI)
2. **Active probe verification** (vs. static inference that hallucinates)
3. **Documented-vs-actual findings panel** (vs. taking the docs at face value)
4. **Continuous re-verification** (vs. one-shot generation that goes stale)
5. **Public corpus of API behavior findings** (network-effect moat that frontier agents can't replicate by retraining)

The public findings index is the long-term moat. Anyone can build the verifier; only one project gets to be the canonical source of "where vendor X's docs are wrong."

## 4. High-level architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                              AWS deployment                                │
│                                                                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │   Crawler    │─▶│  Inference   │─▶│  Probe       │─▶│  Verifier &   │  │
│  │   Service    │  │   Engine     │  │  Orchestrator│  │  Calibrator   │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  └───────────────┘  │
│         │                  │                 │                  │          │
│         ▼                  ▼                 ▼                  ▼          │
│  ┌────────────────────────────────────────────────────────────────────┐   │
│  │              PostgreSQL + pgvector + S3 (artifacts)                │   │
│  │  • documents       • inferred_specs      • probe_results           │   │
│  │  • endpoints       • findings            • runs                    │   │
│  │  • vendors         • generated_artifacts • users / api_keys        │   │
│  │  • findings_index  • drift_events        • sandbox_credentials     │   │
│  └────────────────────────────────────────────────────────────────────┘   │
│         ▲                  ▲                 ▲                  ▲          │
│         │                  │                 │                  │          │
│  ┌──────┴──────────────────┴─────────────────┴──────────────────┴────┐   │
│  │                       FastAPI Backend API                          │   │
│  └────────────────────────────────┬───────────────────────────────────┘   │
│                                   │                                        │
│  ┌──────────────────┐    ┌────────┴─────────┐   ┌────────────────────┐   │
│  │  Emitter (SDK +  │    │   Scheduler      │   │  Findings Indexer  │   │
│  │  MCP + Tests)    │    │ (re-crawl, etc.) │   │ (public corpus)    │   │
│  └──────────────────┘    └──────────────────┘   └────────────────────┘   │
└─────────────────┬──────────────────────────────────────────────────────────┘
                  │
                  ▼
          ┌──────────────────┐
          │  Next.js Web     │
          │  Dashboard       │
          └──────────────────┘
                  │
                  ▼
          ┌──────────────────┐
          │  Public Findings │
          │  Index (separate │
          │  Next.js app)    │
          └──────────────────┘
```

`ASSUMPTION:` Python backend (FastAPI), Next.js for dashboard + public index, Postgres + pgvector for primary store, S3 for generated artifacts and document snapshots, AWS hosting. Reasoning: all your stack, all your operational competence, same shape as Zanzo. Flag if you want Spring Boot for any service — viable but adds polyglot operational cost.

`ASSUMPTION:` LLM = Claude Sonnet for everything (inference, probe planning, finding explanation, emission). Reasoning: structured JSON output is strong, you already use it, and budget control is straightforward.

## 5. Components

### 5.1 Crawler Service

**Responsibility:** Given a documentation URL, recursively fetch the documentation site, extract endpoint candidates (URLs, methods, params, examples), detect auth flow type (OAuth2 / API key / Bearer / Basic).

**Mechanics:**
- Headless browser (Playwright) for JS-rendered docs. Many vendors (Stripe, Zoho, WhatsApp Cloud API) render endpoint docs client-side.
- Domain-scoped — never crawls outside the documentation host.
- Respects `robots.txt`. Configurable polite delays. Stores `User-Agent` clearly identifying the crawler.
- Multi-pass: pass 1 = sitemap/navigation extraction, pass 2 = deep-fetch every endpoint reference, pass 3 = follow code-sample tabs (cURL/Python/Node — each often reveals different parameter shapes).
- Stores **raw HTML + screenshots** per documentation page in S3. Provenance matters; when findings later contradict docs, we need to point at the exact rendered page that was wrong.
- Extracts and stores hyperlink graph for re-crawl prioritization (changed pages first).
- Diff mode: subsequent crawls compute structural diff vs. last snapshot.

**Failure modes handled:**
- Bot detection / WAF — exponential backoff, then surface as `CRAWL_BLOCKED`; user can provide a HAR file as fallback input.
- Login-walled docs — manual session import (cookie paste flow), like instagrapi's session-file pattern.
- API reference scattered across blog posts and Stack Overflow — user can provide additional URLs as supplementary input.

**Config:**
- `DOCS_URL` (entry point)
- `CRAWL_DEPTH` (default 4)
- `RATE_LIMIT_RPS` (default 1)
- `JS_RENDERING` (default true)
- `EXTRA_SOURCES` (list of supplementary URLs)
- `SESSION_COOKIES` (optional, for login-walled docs)

### 5.2 Inference Engine

**Responsibility:** Convert crawled documents into a candidate OpenAPI 3.1 spec with per-endpoint confidence.

**Pipeline:**
1. **Page-to-endpoint segmentation** — Claude reads each documentation page and produces structured candidates: `{path, method, params, request_body_schema, response_schema, examples, source_url, source_quote}`.
2. **Endpoint deduplication and merge** — multiple pages often reference the same endpoint. Merge candidates with conflict tracking — if page A says `user_id` is required and page B says optional, both claims are stored as evidence.
3. **Schema normalization** — coerce candidates to OpenAPI 3.1 types. Generate component schemas where the same object recurs.
4. **Confidence pre-grading** — heuristic based on evidence strength: explicit code samples weighted high, prose mentions weighted lower, conflicts marked uncertain.
5. **Spec emission** — initial inferred spec written to `inferred_specs.payload`.

**Evidence tracking is non-negotiable.** Every endpoint, every parameter, every type carries a list of evidence items: `{type: "code_sample"|"prose"|"example_response"|"openapi_link"|"changelog", source_url, source_quote, page_screenshot_s3_key, llm_confidence}`. When the verifier later catches a contradiction, we know exactly which doc claim was wrong.

**Tooling/auth detection:**
- Auth flow heuristics — keywords + endpoint patterns ("oauth", "Bearer", "X-API-Key" header presence in samples).
- Base URL detection — find the most-common host across code samples.
- Sandbox URL detection — keywords like "sandbox", "test", "dev" — recorded separately. The verifier will need this.
- Rate-limit detection — scrape for "X requests per minute" mentions.

### 5.3 Probe Orchestrator

**Responsibility:** Execute live probes against the user's sandbox credentials to verify the inferred spec.

**This is the moat. Every other component is plumbing.**

**Inputs:**
- Inferred spec
- User's sandbox credentials (stored encrypted, per §10)
- Per-endpoint user-set policy: `READ_ONLY` (default), `READ_WRITE_WITH_CLEANUP`, `SKIP`

**Probe-planning loop (per endpoint):**

1. **Safety classification first.** Every endpoint gets classified by LLM + heuristics into:
   - `SAFE_READ` — GET on collections, GET on resource by id, search endpoints
   - `WRITE_REVERSIBLE` — POST/PUT/PATCH where the resource type has a known DELETE
   - `WRITE_IRREVERSIBLE` — POST that sends emails, charges money, triggers webhooks to third parties, etc.
   - `DESTRUCTIVE` — DELETE endpoints
   - `UNKNOWN` — couldn't classify
   - Only `SAFE_READ` runs by default. Everything else requires explicit per-endpoint user opt-in.

2. **Parameter synthesis.** For each safe endpoint, synthesize valid parameter values:
   - Use code-sample values from docs where present
   - Use type-based generators (strings → faker, UUIDs → uuid4, dates → recent timestamps)
   - For ID-typed params, first call the relevant LIST/index endpoint to harvest real IDs (chained probing)
   - Multiple parameter sets per endpoint (happy path + edge cases like empty strings, max-length values, unicode)

3. **Execute probe.** HTTP call to the sandbox. Record:
   - Request: method, URL, headers, body
   - Response: status, headers, body, latency
   - Timing relative to other probes (for rate-limit detection)
   - Any error patterns

4. **Observe and classify outcomes.**
   - `MATCH` — response matches inferred schema
   - `SCHEMA_DRIFT_NULLABLE` — field expected, got null (minor)
   - `SCHEMA_DRIFT_TYPE` — expected int, got string (deviation finding)
   - `SCHEMA_DRIFT_MISSING_FIELD` — docs say field returned, actually absent (deviation finding)
   - `SCHEMA_DRIFT_EXTRA_FIELD` — actual response has fields docs don't mention (deviation finding)
   - `AUTH_REQUIRED_BUT_UNDOCUMENTED` — endpoint required auth method docs didn't list
   - `PARAM_REQUIRED_BUT_UNDOCUMENTED` — endpoint rejected request that docs said was valid
   - `RATE_LIMITED` — record rate-limit pattern
   - `ENDPOINT_404` — docs reference endpoint that doesn't exist
   - `ERROR_SHAPE` — error response shape (often different from success shape, often undocumented)

5. **Exploration on drift.** When drift is detected, the orchestrator runs an *exploration loop*:
   - Try variations of the request (different param values, omit optional params, vary auth)
   - Goal: figure out what the actual behavior is, not just that docs are wrong
   - Bounded by per-endpoint exploration budget (default: 20 additional probes, $1 LLM-call ceiling)
   - Result: a documented hypothesis about real behavior, e.g., *"The `since` parameter is documented as ISO datetime but only accepts Unix timestamps; documented format returns 400"*

6. **Cleanup if WRITE_REVERSIBLE.** Any created resource is paired with a DELETE call. Failure to clean up is loud — surfaced in dashboard, user notified.

**Sandbox safety rails:**

- **Per-endpoint kill switch** — user can disable any endpoint before/during the run
- **Global probe budget** — user sets max-spend in dollars and max-probes count per run
- **Domain allowlist** — probes only ever hit the configured base URLs; an LLM-suggested target outside the allowlist is rejected
- **Destructive-endpoint quarantine** — never auto-probed regardless of LLM classification confidence
- **Rate-limit auto-throttle** — back off automatically when 429s appear; respect `Retry-After`
- **Audit log** — every probe call written to durable log with cryptographic chain (each entry hashes prior entry) so probe history is tamper-evident

**Cost ceiling:** Probe phase costs are bounded. Default: $5 LLM + $2 transit per vendor first run. Estimated and quoted before the run starts; user must confirm.

### 5.4 Verifier & Calibrator

**Responsibility:** Reconcile probe outcomes against inferred spec; produce final spec and findings.

**For each endpoint, calibrator computes:**

- **Verified confidence** — 0.0 to 1.0, based on:
  - Did probes successfully exercise the endpoint? (+)
  - Did docs match reality? (+)
  - Were there schema drifts? (-, weighted by drift type)
  - Were there auth/param surprises? (-)
  - Was the endpoint reachable at all? (binary gate)
- **Status flags:** `VERIFIED`, `PARTIAL` (probed but couldn't fully verify), `DOCS_ONLY` (no probe), `BROKEN_IN_DOCS` (docs reference, endpoint doesn't exist), `BLOCKED` (couldn't probe due to permission/quota).

**For each finding (where reality ≠ docs):**

- Generate a structured finding: `{endpoint, severity, claim_in_docs, observed_reality, evidence: {probe_ids}, suggested_correction, llm_explanation}`
- Stored in `findings` table
- Flagged for inclusion in the Findings report
- Eligible for promotion to the public findings index (per §5.8)

**Spec finalization:**
- Patches inferred spec with observed truth where probes had high confidence
- Annotates spec extensions with finding references (`x-findings: [...]`)
- Emits final OpenAPI 3.1 + machine-readable findings JSON

### 5.5 Emitter

**Responsibility:** Generate consumable artifacts from the verified spec.

**Artifacts produced:**

1. **Typed Python SDK** (using `datamodel-code-generator` + custom templates for client class structure, retries, auth helpers)
2. **Typed TypeScript SDK** (using `openapi-typescript-codegen` or custom templates)
3. **MCP server** (FastMCP-based Python server exposing each verified endpoint as an MCP tool; tool descriptions include findings inline so the consuming agent knows where docs lied)
4. **Test suite** — generated pytest tests that replay probe scenarios; intended to be run continuously to catch vendor behavior changes
5. **Findings report** — Markdown document, human-readable, with one section per finding, severity-ordered, including evidence links and reproduction steps
6. **OpenAPI 3.1 spec file** — the final verified spec, with `x-veritas-*` extensions documenting verification status per endpoint

All artifacts written to S3, downloadable as a zip, optionally pushed to a connected GitHub repo (user-provided fine-grained PAT, scoped to a single repo, never their global token).

### 5.6 Scheduler

**Responsibility:** Periodic re-crawl + re-verify to catch drift.

**Mechanics:**
- Per-vendor cron schedule (default: weekly)
- Re-crawl docs; structural diff vs. last snapshot
- If docs changed in any endpoint: re-infer that endpoint, re-probe
- If probes drift (reality changed though docs didn't): generate a `drift_event`, notify the user (email/webhook)
- Emit new artifacts on every change; tag with semantic version
- Diff report between runs surfaced in dashboard

**Drift event types:**
- `DOCS_CHANGED` — vendor updated documentation
- `BEHAVIOR_CHANGED` — probes show different behavior than last run
- `ENDPOINT_REMOVED` — endpoint no longer in docs
- `ENDPOINT_ADDED` — new endpoint discovered

### 5.7 FastAPI Backend

**Surface (REST, JSON):**

Vendors and runs:
- `POST /vendors` — register a new vendor: name, docs_url, sandbox_base_url, auth_type
- `GET /vendors` — list, with status per vendor
- `GET /vendors/{id}` — vendor detail incl. last run summary
- `DELETE /vendors/{id}` — remove (also deletes runs, artifacts)
- `POST /vendors/{id}/runs` — kick off a new run; returns cost estimate, requires confirmation
- `POST /vendors/{id}/runs/{run_id}/confirm` — confirm cost, actually start
- `GET /runs/{run_id}` — run status, progress
- `GET /runs/{run_id}/findings` — findings list
- `GET /runs/{run_id}/artifacts` — artifact download URLs
- `POST /runs/{run_id}/cancel` — cancel mid-run

Endpoint controls:
- `GET /vendors/{id}/endpoints` — full endpoint list w/ status
- `PATCH /vendors/{id}/endpoints/{endpoint_id}` — set per-endpoint policy (READ_ONLY / READ_WRITE / SKIP / etc.)
- `POST /vendors/{id}/endpoints/{endpoint_id}/reprobe` — re-run probe on a single endpoint

Credentials:
- `POST /vendors/{id}/credentials` — store encrypted sandbox creds
- `DELETE /vendors/{id}/credentials` — remove

Findings:
- `GET /findings` — your findings, filterable
- `POST /findings/{id}/promote-to-public` — opt-in to publish a finding to the public index
- `POST /findings/{id}/dispute` — user disagrees with a finding (e.g., the docs are correct, the probe was wrong) — feeds back into calibration

Public findings index (separate authn boundary, see §5.8):
- `GET /public/findings` — paginated, filterable by vendor, severity, date
- `GET /public/findings/{id}` — finding detail
- `GET /public/vendors` — list of vendors with public findings
- `POST /public/findings/{id}/upvote` — community signal (rate-limited per IP)
- `POST /public/findings/{id}/disputes` — community can dispute a finding

Auth:
- `POST /auth/signup`, `POST /auth/login` — standard email/password + magic link
- `POST /auth/tokens` — generate API tokens (for users who want to script the system)
- `GET /me` — current user

**Auth implementation:** JWT, session refresh, per-user data scoping at the row level. Multi-user from day 1 because Zanzo's instinct was right — adoption needs a hosted-trial path even if self-host is the primary delivery.

### 5.8 Public Findings Index

**Responsibility:** Public-facing corpus of verified "docs say X, reality says Y" findings.

**Why this exists:** It's the long-term defensible moat. The verifier can be replicated; the accumulated corpus of vendor behavior findings cannot easily be retroactively reproduced. Frontier agents can re-build the tool tomorrow; they can't undo 18 months of verified findings labeled with reproducible probe scenarios.

**Mechanics:**
- Separate Next.js app, public, no auth required to read
- Sources: findings any user has opted in to publish via `POST /findings/{id}/promote-to-public`
- Strict moderation rules:
  - No credentials, no PII in published findings — automatic redaction on promotion
  - LLM-assisted content review before publish (defamation risk against vendors)
  - User attribution optional (anonymous publish allowed by default)
  - Vendors can request takedown via a documented process; finding is hidden pending review, evidence is preserved
- Findings include reproducible probe scenario (sanitized) so anyone can verify the finding themselves
- Community can upvote / dispute findings
- Each finding gets a permanent shareable URL
- RSS feed per vendor — *"Stripe API findings"* feed is exactly the kind of thing that goes around Twitter

**Browsing UI:**
- Search by vendor, severity, finding type, date
- "Top 10 most-broken APIs this quarter" leaderboard
- Per-vendor page showing finding history
- Markdown export for any finding (so users can paste it into Slack/issues)

**Why this turns the corner from "tool" to "product":** Free users get value (browse findings, search vendor docs-vs-reality), paid users get the verifier itself. The free tier itself produces SEO + recruitment top of funnel for the paid product.

### 5.9 Web Dashboard (Authenticated)

**Pages:**

- **Home / vendors list** — grid of vendors with status badges (last run, finding count, verification health %)
- **Vendor detail** — endpoint tree, per-endpoint status, findings panel, artifacts download, schedule controls, credentials management
- **Run detail** — live progress during runs, cost-so-far counter, probe log streaming, findings as they appear, kill switch
- **Endpoint detail** — full probe history for one endpoint, raw request/response pairs, edit-policy controls
- **Findings inbox** — all findings across your vendors, filterable, with bulk actions (promote / dispute / dismiss)
- **Drift history** — timeline of changes across all vendors
- **Settings** — billing (future), API tokens, GitHub integration, notification preferences
- **Public corpus link** — outbound link to the public findings index

**Styling:**

`ASSUMPTION:` Tailwind + shadcn/ui, dark-mode default, same template family as Zanzo. You ship a polished design in an evening — proved by Zanzo's site.

### 5.10 Findings Indexer (background service)

**Responsibility:** Keeps the public findings index searchable + ranked.

- Embeddings for findings (so search by natural language works — *"endpoints where auth requirements aren't documented"*)
- Rebuild search index on new finding promotion
- Daily aggregate stats (top-disputed vendors, most-active week, etc.)
- Webhook out to RSS, optional Twitter/Bluesky autopost (skip unless explicitly enabled)

## 6. Data model

Postgres. Tables (annotated):

### `users`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `email` | text UNIQUE | |
| `password_hash` | text | argon2 |
| `created_at` | timestamptz | |
| `plan` | enum | `FREE`, `PAID` — future; FREE for now |

### `vendors`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `user_id` | UUID FK → users | |
| `name` | text | |
| `docs_url` | text | |
| `sandbox_base_url` | text | |
| `prod_base_url` | text | nullable; never auto-probed |
| `auth_type` | enum | `OAUTH2`, `API_KEY`, `BEARER`, `BASIC`, `UNKNOWN` |
| `schedule_cron` | text | nullable; weekly default |
| `last_run_id` | UUID FK → runs | |

### `documents`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `vendor_id` | UUID FK → vendors | |
| `url` | text | |
| `fetched_at` | timestamptz | |
| `content_hash` | text | dedup |
| `s3_key_html` | text | raw HTML |
| `s3_key_screenshot` | text | rendered screenshot |
| `crawl_pass` | int | 1, 2, 3 |

### `endpoints`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `vendor_id` | UUID FK | |
| `method` | text | GET/POST/etc. |
| `path` | text | |
| `unique_key` | text UNIQUE | `vendor_id + method + path` |
| `safety_class` | enum | per §5.3 |
| `user_policy` | enum | `READ_ONLY`, `READ_WRITE_WITH_CLEANUP`, `SKIP` |
| `verified_confidence` | float | 0..1 |
| `status` | enum | `VERIFIED`, `PARTIAL`, `DOCS_ONLY`, `BROKEN_IN_DOCS`, `BLOCKED` |
| `first_seen_at` | timestamptz | |
| `last_verified_at` | timestamptz | |

### `endpoint_evidence`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `endpoint_id` | UUID FK | |
| `evidence_type` | enum | `code_sample`, `prose`, `example_response`, `openapi_link`, `changelog` |
| `source_document_id` | UUID FK → documents | |
| `source_quote` | text | the actual extracted snippet |
| `llm_confidence` | float | |

### `inferred_specs`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `run_id` | UUID FK | |
| `payload` | jsonb | full OpenAPI 3.1 |
| `created_at` | timestamptz | |

### `runs`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `vendor_id` | UUID FK | |
| `started_at` | timestamptz | |
| `completed_at` | timestamptz | |
| `status` | enum | `PENDING_CONFIRM`, `CRAWLING`, `INFERRING`, `PROBING`, `VERIFYING`, `EMITTING`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `cost_estimate_usd` | numeric | shown to user pre-confirm |
| `cost_actual_usd` | numeric | running total |
| `cost_breakdown` | jsonb | llm vs probe transit |
| `trigger` | enum | `MANUAL`, `SCHEDULED`, `WEBHOOK` |

### `probe_results`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `run_id` | UUID FK | |
| `endpoint_id` | UUID FK | |
| `attempt_number` | int | for exploration loops |
| `request` | jsonb | full request shape |
| `response` | jsonb | full response shape (truncated for huge bodies, stored to S3) |
| `latency_ms` | int | |
| `outcome` | enum | per §5.3 outcomes |
| `timestamp` | timestamptz | |
| `prev_entry_hash` | text | cryptographic chain |
| `entry_hash` | text | sha256 of (request + response + prev_hash) |

### `findings`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `run_id` | UUID FK | |
| `endpoint_id` | UUID FK | |
| `severity` | enum | `INFO`, `MINOR`, `MAJOR`, `CRITICAL` |
| `claim_in_docs` | text | what docs said |
| `claim_in_docs_evidence_ids` | UUID[] | refs into endpoint_evidence |
| `observed_reality` | text | what probes saw |
| `observed_reality_probe_ids` | UUID[] | refs into probe_results |
| `suggested_correction` | text | LLM-generated patch suggestion |
| `llm_explanation` | text | human-readable summary |
| `user_status` | enum | `OPEN`, `DISPUTED`, `DISMISSED`, `PROMOTED_PUBLIC` |
| `public_finding_id` | UUID FK → public_findings | nullable |

### `public_findings`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `source_finding_id` | UUID FK → findings | |
| `vendor_name` | text | denormalized |
| `endpoint_method` | text | denormalized |
| `endpoint_path` | text | denormalized |
| `severity` | enum | |
| `redacted_claim_docs` | text | PII/cred-scrubbed |
| `redacted_observed_reality` | text | |
| `reproduction_steps` | text | sanitized |
| `embedding` | vector(1536) | pgvector for semantic search |
| `published_at` | timestamptz | |
| `upvotes` | int | |
| `dispute_count` | int | |
| `is_takedown` | bool | vendor requested removal |

### `drift_events`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `vendor_id` | UUID FK | |
| `endpoint_id` | UUID FK | nullable |
| `event_type` | enum | per §5.6 |
| `prev_run_id` | UUID FK | |
| `curr_run_id` | UUID FK | |
| `summary` | text | LLM-generated |
| `notified_at` | timestamptz | |

### `generated_artifacts`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `run_id` | UUID FK | |
| `artifact_type` | enum | `PYTHON_SDK`, `TYPESCRIPT_SDK`, `MCP_SERVER`, `TEST_SUITE`, `FINDINGS_MD`, `OPENAPI_SPEC`, `ZIP_BUNDLE` |
| `s3_key` | text | |
| `version_tag` | text | semver-ish |
| `created_at` | timestamptz | |

### `sandbox_credentials`
| column | type | notes |
|---|---|---|
| `id` | UUID PK | |
| `vendor_id` | UUID FK | |
| `encrypted_payload` | bytea | per §10 |
| `kms_key_id` | text | |
| `created_at` | timestamptz | |
| `last_used_at` | timestamptz | |

## 7. Data flow / sequences

### Happy-path first run

1. User registers a vendor: docs URL, sandbox base URL, auth type.
2. User pastes sandbox credentials → encrypted, stored.
3. User clicks "Run." Backend computes cost estimate ($X.YZ LLM + probes), shows dialog: "Estimated cost up to $5.00, max 20 probes per endpoint exploration. Proceed?"
4. User confirms. Run starts. Status `CRAWLING`.
5. Crawler runs (typically 5–15 minutes depending on doc site). Stores HTML + screenshots.
6. Status flips `INFERRING`. Claude reads documents, produces endpoint candidates, dedupes, normalizes, emits initial spec with evidence pointers.
7. Status flips `PROBING`. Each endpoint classified for safety. SAFE_READ endpoints auto-probe. Others queue with "needs your approval" badges; the run *continues* on safe endpoints while user approves the rest async.
8. Per endpoint: probe → observe → if drift, explore (bounded) → record probe_results.
9. Status flips `VERIFYING`. Calibrator reconciles probes vs. spec, produces findings, computes per-endpoint confidence.
10. Status flips `EMITTING`. SDKs, MCP server, tests, findings.md, OpenAPI yaml all generated and uploaded to S3.
11. Status `COMPLETED`. User notified. Dashboard shows run summary: N endpoints verified, M findings, $cost actual. Artifacts ready to download.

### Re-run (scheduled or manual)

1. Scheduler triggers.
2. Crawler runs in diff mode. Compares snapshot to last run.
3. If no doc changes → just re-probe (cheap), checking for behavior drift.
4. If doc changes → re-infer changed endpoints only, re-probe those.
5. Drift events generated. User notified if any.
6. New artifacts emitted with bumped version tag.

### Finding promotion

1. User views finding in inbox.
2. Clicks "Promote to public."
3. System runs sanitization: strip credentials, PII, internal IDs. Re-write reproduction steps to be vendor-account-agnostic.
4. LLM reviews for defamation risk (vendor names allowed, accusations of fraud/malice not).
5. Preview shown to user; they edit and confirm.
6. Finding goes live in public index.

## 8. External dependencies — what each does and why

| Dependency | Purpose | Why this one |
|---|---|---|
| Playwright | JS-rendered doc crawling | Industry standard, handles SPA docs (Stripe-style) |
| `datamodel-code-generator` | OpenAPI → Python types | Mature, type-rich |
| `openapi-typescript-codegen` | OpenAPI → TS client | Mature |
| FastMCP | MCP server scaffolding | Official Python framework |
| Claude API (Anthropic) | All LLM calls | Best structured JSON, you have access |
| OpenAI Embeddings | findings semantic search | Cheap (`text-embedding-3-small`) |
| AWS Secrets Manager + KMS | Credential encryption | Standard pattern |
| Postgres + pgvector | Primary store | One DB for relational + vector |
| AWS S3 | Documents + artifacts | Standard |
| AWS SQS | Job queue for run pipeline | Native, cheap |
| AWS EC2 / ECS | Compute | You know AWS |
| Next.js | Dashboard + public index | Same as Zanzo |
| Tailwind + shadcn/ui | Styling | Same as Zanzo |
| Stripe (future) | Billing | When you start charging |

## 9. Cost model at typical use

Per first run on a mid-size API (~50 endpoints, ~200 doc pages):

- Crawl: $0 (CPU)
- Inference: ~$3–5 LLM (Claude Sonnet, batched)
- Probing: $1–2 LLM (planning) + $0.50 transit (sandbox API calls)
- Verification + finding generation: $1 LLM
- Emission: $0.50 LLM

**~$5–10 per vendor first run.** Subsequent re-runs (weekly): $1–2 each.

AWS infra cost: ~$30–50/month (single small EC2, db.t4g.small RDS, S3 for documents + artifacts, SQS).

Total to operate for yourself + a couple of friends testing: ~$50/month.

## 10. Security and credential handling — explicit because this is the riskiest surface

**Threat model:** You are storing other people's API credentials. A compromise leaks credentials for whatever sandbox accounts users provided. This is a non-trivial responsibility. Plan accordingly.

**Storage:**
- All credentials encrypted at rest with AWS KMS-managed keys
- Per-user encryption envelope: master key wraps a per-user DEK
- Database stores only `encrypted_payload + kms_key_id`
- Decryption happens in-memory inside the probe orchestrator process only
- No credentials ever logged
- No credentials in error messages
- No credentials shown in dashboard UI after initial save (write-only field)

**Probe-time safety:**
- Outbound HTTPS only — strict TLS verification
- Allowlisted target hosts only (the configured base URLs)
- No follow-redirects across domains
- All probe traffic routed through a dedicated egress (specific IP) so users can allowlist it on their sandbox account if needed
- Probes never log response bodies in plaintext to anywhere except the encrypted Postgres column

**User responsibilities (documented prominently):**
- Provide *sandbox* credentials only, never production. Dashboard explicitly warns and asks confirmation
- Use tightly-scoped credentials when possible (e.g., a key with read-only access)
- The system runs in your AWS for self-hosters — your operational responsibility for the data

**On the hosted version (later):**
- SOC2 path is plausible but expensive — start with strong primitives and explicit user agreements
- Document everything in a security.md

## 11. Open questions Claude Code should ask before starting

1. **Which 3 vendors do you want as the V1 demonstration corpus?** (Suggest: Zoho CRM, WHAPI/WhatsApp, Ringg — your felt-pain anchors)
2. **Self-host only or hosted-trial-plus-self-host on day 1?** (Recommend self-host primary, hosted-trial as a deployed instance you offer for evaluation)
3. **GitHub integration depth: read-only example pull, OR write access to push generated SDKs as PRs?** (Recommend read-only V1)
4. **Public index moderation: pure user-driven with reactive vendor-takedown, OR LLM-prefilter with a human moderation queue?** (Recommend LLM-prefilter for legal cover)
5. **For destructive endpoints in probing: never auto-probe, OR allow with explicit per-endpoint user confirmation?** (Recommend never auto, even with confirmation — too risky)
6. **Billing infrastructure: build now or stub for later?** (Recommend stub)
7. **Webhook for drift events: email only, or Slack/Discord/webhook URL options?** (Recommend webhook URL + email V1)

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Frontier agents one-shot the per-vendor case ad hoc | Verification loop with calibrated confidence + accumulated findings corpus is what they can't replicate per-session |
| IBM patent on Doc2Spec (US 10942708) | Personal/OSS use isn't enforced against; flag for any commercial-scale future |
| Konfig sunset shows commercial path is hard | Sell to consumers, not vendors; positioning matters |
| Credential leak | Strong encryption, audit log, never log, never display |
| Probes break production by accident | Sandbox URLs only, allowlist, destructive quarantine, kill switch |
| Vendor sues over public findings | LLM moderation, takedown process, factual claims only |
| Vendor changes docs constantly | That's the feature — scheduled re-crawl + drift events catch it |
| Crawler gets blocked by WAF | Polite delays, surface as CRAWL_BLOCKED, HAR fallback input |
| LLM hallucinates findings | Evidence chain required — every finding cites probe_ids + evidence_ids; dispute mechanism for false positives |
| Scope creep (this happens to every project like this) | This spec is the ceiling. Cut from here, don't add. |

## 13. README content for the public repo

When you ship this open-source, the README should cover:

1. What it does (the §3 wedge in one paragraph)
2. The 30-second demo GIF (build this; Zanzo proves you can)
3. Why this exists (your felt-pain story — the months of Zoho/WHAPI/Ringg manual work, framed authentically)
4. **The honest comparison** to Stainless / Speakeasy / Fern / APIMatic / Konfig (sunset) / Jentic / SpeCrawler / RESTSpecIT / IBM Doc2Spec — what they do, what we do differently, why
5. Setup: clone, fill `.env`, `docker-compose up`, sign up, register your first vendor, paste sandbox creds, run
6. **Big honest section on credential handling** — exactly how creds are stored, what you have to trust, why sandbox-only
7. Architecture diagram (same as §4)
8. Public findings index link
9. Extending: how to add a new vendor template, how to swap LLM, how to swap emitter
10. License: MIT
11. "Personal project, no SLA, PRs welcome"

## 14. What "done" means

Demo video script:

1. *"I've been integrating against Zoho CRM, WHAPI, and Ringg manually for months. Their docs are wrong constantly. Here's what I built."*
2. Register Zoho CRM in dashboard. Paste sandbox key. Click Run.
3. Cost estimate appears. Confirm.
4. Live progress: crawler scrolls through Zoho's docs site (screenshots streaming in), inference produces endpoint candidates, probes start firing.
5. Findings appear in sidebar live: *"Endpoint `/crm/v3/Leads` documents `id` as integer, returns string. 4 other endpoints show same pattern."* Click to expand — full evidence chain.
6. Run completes. Click "Download artifacts." User unzips: `zoho_crm_sdk/` (Python), `zoho_crm_sdk_ts/` (TypeScript), `zoho_crm_mcp/` (MCP server), `tests/` (pytest), `findings.md`, `openapi.yaml`.
7. Open Claude Code. Configure the generated MCP server. Type: *"Create a lead for Acme Corp."* Watch Claude use the verified MCP server, complete with finding-aware tool descriptions, to create the lead successfully on the first try.
8. Cut to public findings index. Browse. *"Here's the public corpus: 200+ verified findings across 30+ APIs, contributed by people running this."*

That's the demo. That's the FAANG-interview conversation. That's the resume artifact.

> **Build companion:** the "how we're building it" doc is
> `docs/superpowers/specs/2026-06-14-verifying-integration-compiler-design.md`. Read that
> alongside this one.

## 15.5. Build decisions & novel additions (locked 2026-06-14)

Decisions taken before build (full rationale in the design companion doc):

- **Stack: polyglot.** Spring Boot (Java 21) control plane — REST API, JWT auth, CRUD,
  credential encryption, Quartz scheduler, SSE, public-index API + pgvector search. Python 3.12
  compute plane — the crawl→infer→probe→verify→emit engine and all LLM/embedding work. They
  couple only through the **Postgres schema** (owned by Flyway) and a **job queue**.
- **Local-first.** Runs on `docker-compose up` with zero AWS. Every cloud touchpoint is an
  interface with a local default (MinIO→S3, Redis→SQS, local-envelope→KMS).
- **LLM = Gemini** (`gemini-2.5-pro`/`-flash`, pluggable), not Claude — per available key. A
  fake LLM client backs all tests so CI stays offline and free.
- **Demo/test corpus = public reproducible APIs** (Stripe test, GitHub, OpenWeather, httpbin)
  so a reviewer can run it without private credentials.
- §11 answers adopted as the spec recommends: never auto-probe destructive endpoints;
  read-only GitHub V1; billing stubbed; LLM-prefilter moderation; webhook+email drift notify;
  multi-user from day one.

**Four novel additions** (folded into the relevant components):

1. **Trustless attestation bundles + replay cassettes** — every probe recorded as a sanitized,
   replayable cassette; each finding ships an Ed25519-signed bundle anyone can re-run to confirm
   it *without credentials*. Makes the public corpus independently verifiable. (Probe + Emitter.)
2. **Adversarial finding verification** — N independent LLM "skeptic" passes try to refute each
   finding before it's recorded; only survivors are kept. Kills hallucinated findings. (Verifier.)
3. **Semantic diff → breaking-change → auto-SemVer → CI tripwire** — classify drift as
   breaking/non-breaking, compute the SDK semver bump, emit a GitHub Action that fails the
   *consumer's* build on vendor drift. (Scheduler + Emitter.)
4. **Calibrated confidence** — make `verified_confidence` statistically honest via isotonic
   regression over predicted-vs-actual match rate; expose a reliability curve. (Calibrator.)

Plus a **Budget governor**: a hard dollar/probe ceiling every LLM and probe call charges
against; on exceed the run stops cleanly and is marked partial.

## 15. What's explicitly out of scope

- Production-credential support (sandbox only, by design)
- Destructive endpoint auto-probing (always manual confirmation)
- Vendor-side integration partnerships (we never sell to vendors)
- Spec-conformance certification programs (not us)
- Cross-vendor data migration tools (different product entirely)
- LLM model agnosticism (Claude only V1; swap later if needed)
- Mobile app (web only, responsive)
- Real-time collaborative editing of findings (one-user-at-a-time per finding for V1)

---
