# Multi-key, multi-provider LLM rotation pool

**Date:** 2026-06-16
**Status:** approved

## Goal

Let a user store any number of **named** LLM API keys (Gemini / Anthropic / OpenAI),
mark which are **active**, and have the engine round-robin every LLM call across all
active keys — mixing providers freely — to spread free-tier limits and cost. Replaces
the single per-user key.

## Behavior

- Store N named keys per user. Provider is auto-detected from the key prefix
  (`sk-ant-`→anthropic, `sk-`→openai, `AIza`/`AQ.`→gemini).
- Each key carries **one model** used for all its calls (both smart and fast tiers map
  to that single model). Default model per provider; user-overridable.
- "Active" keys form a **rotation pool**: each LLM call picks the next active key
  round-robin, regardless of provider. On a retryable error (rate-limit / 5xx) the pool
  advances to the next key.
- No active keys → fall back to the `.env` path (`LLM_PROVIDER`/`GEMINI_API_KEYS`) or fake.

## Data model — Flyway `V3__user_llm_keys.sql`

```
user_llm_keys(
  id            uuid pk,
  user_id       uuid not null references users(id) on delete cascade,
  name          text not null,
  provider      text not null,            -- anthropic | openai | gemini
  model         text not null,
  key_encrypted bytea not null,           -- envelope-encrypted (same as before)
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  last_used_at  timestamptz,
  unique (user_id, name)
)
```

Drops `users.llm_api_key_encrypted` (single-key column from V2). No production data to
preserve; keys are re-added in the new UI.

## app-api (Java)

- `UserLlmKey` entity + `UserLlmKeyRepository` + `UserLlmKeyService`
  (detect provider, default model, envelope-encrypt; never returns plaintext — only a
  masked preview like `AIza••••YmQ`).
- `ProviderDetect` util (prefix → provider), mirrors the engine.
- Replace `LlmKeyController` with:
  - `GET    /me/llm-keys` → list `{id,name,provider,model,maskedKey,isActive,createdAt}`
  - `POST   /me/llm-keys` `{name, key, model?}`
  - `PATCH  /me/llm-keys/{id}` `{isActive?, model?, name?}`
  - `DELETE /me/llm-keys/{id}`
- `MeResponse.hasLlmKey` → true when the user has ≥1 active key.

## engine

- `db/models.py`: add `UserLlmKey`; drop `User.llm_api_key_encrypted`.
- `adapters/llm/pool.py`: `PooledLLMClient(LLMClient)` wrapping one sub-client per key
  (`api_keys=[k]`, `model_smart=model_fast=model`); `generate_json` round-robins per call
  and fails over on retryable errors.
- `jobs/run_pipeline.py`: `resolve_user_llm_keys(run)` → active `(provider, key, model)`
  list (decrypted); build the pool, else fall back.

## Frontend (Settings)

- Keys manager: rows `name · provider badge · masked key · model · active checkbox ·
  delete`, plus an "Add key" form (name + key; provider auto-detected on paste; model
  default per provider, editable). Active checkboxes are the rotation pool.
- Fold in: API-token usage hint (#4) and avatar skeleton instead of `?` (#2).

## Testing

- engine: pool round-robin + failover; single active key; per-key model applied;
  resolve_user_llm_keys round-trips active-only.
- app-api: CRUD IT (create/list-masked/activate/delete), `/me` reflects active count.
- frontend: tsc + lint clean; live E2E against `docker compose up`.

## Commits (granular, TDD, pushed per unit)

Backend: V3 migration → engine model → PooledLLMClient(+test) → resolve+wire(+test) →
Java entity/repo → detect util(+test) → service(+test) → endpoints(+IT) → me.
Frontend: api hooks → keys UI → token docs → avatar.
