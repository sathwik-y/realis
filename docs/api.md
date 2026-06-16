# Control-plane API

Base URL in local dev: `http://localhost:8080`. All requests and responses are JSON unless noted.

## Authentication

Two bearer credentials are accepted on the `Authorization` header, both resolved to a user id by
`JwtAuthFilter`:

- **JWT access token** — returned by signup/login/refresh. Short-lived.
- **API token** — a `vic_`-prefixed token minted at `POST /auth/tokens`, for scripting. Long-lived,
  revocable, shown once.

```
Authorization: Bearer <jwt-access-token | vic_...>
```

Public (no auth): `/auth/*`, `/public/*`, `/health`. Everything else requires a bearer. Every
authenticated resource is scoped to the caller — another user's vendor, run, or finding returns 404.

The web dashboard never handles tokens directly: a Next.js BFF stores the JWT pair in httpOnly
cookies and attaches the bearer server-side (so the API needs no CORS changes).

## Auth

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/auth/signup` | `{email, password}` | `{accessToken, refreshToken, expiresIn}` |
| POST | `/auth/login` | `{email, password}` | `{accessToken, refreshToken, expiresIn}` |
| POST | `/auth/refresh` | `{refreshToken}` | `{accessToken, refreshToken, expiresIn}` |
| POST | `/auth/tokens` | `{name?}` | `{id, token}` — the `vic_` token, shown once |

## Account

| Method | Path | Notes |
|---|---|---|
| GET | `/me` | `{id, email, plan, hasLlmKey, createdAt}`. `hasLlmKey` = has ≥1 active LLM key |
| GET | `/me/llm-keys` | List keys — masked preview only, never the raw key |
| POST | `/me/llm-keys` | `{name, key, model?}` — provider auto-detected from the key prefix |
| PATCH | `/me/llm-keys/{id}` | `{isActive?, model?, name?}` |
| DELETE | `/me/llm-keys/{id}` | Remove a key |

The set of **active** keys is the engine's rotation pool — see [engine.md](engine.md#llm-providers).

## Vendors

| Method | Path | Notes |
|---|---|---|
| POST | `/vendors` | `{name, docsUrl, sandboxBaseUrl?, prodBaseUrl?, authType?}` |
| GET | `/vendors` | The caller's vendors |
| GET | `/vendors/{id}` | One vendor (includes `lastRunId` for resuming the latest run) |
| DELETE | `/vendors/{id}` | Cascades runs, endpoints, credentials, etc. |
| PUT | `/vendors/{id}/schedule` | `{cron}` (null clears it) — opt into scheduled reruns |
| POST | `/vendors/{id}/credentials` | `{value}` — sandbox credential, envelope-encrypted |
| DELETE | `/vendors/{id}/credentials` | Remove the sandbox credential |
| GET | `/vendors/{id}/endpoints` | The inferred + verified endpoint catalog |
| PATCH | `/vendors/{id}/endpoints/{endpointId}` | `{userPolicy}` — e.g. allow/deny probing |

## Runs

A run goes `PENDING_CONFIRM → CRAWLING → INFERRING → PROBING → VERIFYING → EMITTING → COMPLETED`,
or to `FAILED` / `CANCELLED`.

| Method | Path | Notes |
|---|---|---|
| POST | `/vendors/{id}/runs` | `{maxUsd?, maxProbes?}` — creates `PENDING_CONFIRM` with a cost estimate |
| POST | `/runs/{id}/confirm` | Starts it: status → `CRAWLING`, enqueues `RUN_PIPELINE` |
| GET | `/runs/{id}` | Full run incl. status, cost, progress, timestamps |
| POST | `/runs/{id}/cancel` | Cancel a non-terminal run |
| GET | `/runs/{id}/findings` | Findings for the run |
| GET | `/runs/{id}/artifacts` | Generated artifacts (SDKs, MCP server, tests, report) |
| GET | `/runs/{id}/artifacts/{artifactId}/download` | 302 to a presigned blob URL |
| GET | `/runs/{id}/events` | **SSE** live progress (poll-based, emits on status change) |

## Findings (private → public)

| Method | Path | Notes |
|---|---|---|
| POST | `/findings/{id}/promote-to-public` | Publish a confirmed finding (enqueues `PUBLISH_FINDING`) |
| POST | `/findings/{id}/dispute` | Mark disputed |
| POST | `/findings/{id}/dismiss` | Dismiss |

## Public (no auth)

| Method | Path | Notes |
|---|---|---|
| GET | `/public/findings` | List/search the public corpus (`?q=` runs pgvector semantic search) |
| GET | `/public/findings/{id}` | One public finding |
| GET | `/public/vendors` | Vendors with public findings |
| GET | `/public/leaderboard` | Most-affected vendors |
| POST | `/public/findings/{id}/upvote` | Rate-limited by IP |
| GET | `/public/vendors/{name}/rss` | Per-vendor RSS feed |
| GET | `/public/findings/{id}/attestation` | Download the signed attestation bundle |
| POST | `/public/attestations/verify` | Verify an attestation bundle (no credentials needed) |

## Health

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness — `{service, app, status}` |
