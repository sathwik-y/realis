-- Multiple named bring-your-own LLM keys per user (Gemini / Anthropic / OpenAI). Each key is
-- envelope-encrypted at rest (AAD = the owning user's id), byte-compatible with the engine's
-- LocalEnvelopeKeyManager. The set of is_active keys is the engine's rotation pool. This replaces
-- the single users.llm_api_key_encrypted column added in V2.
CREATE TABLE user_llm_keys (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    provider      TEXT NOT NULL,
    model         TEXT NOT NULL,
    key_encrypted BYTEA NOT NULL,
    key_preview   TEXT NOT NULL DEFAULT '',
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at  TIMESTAMPTZ,
    UNIQUE (user_id, name)
);

CREATE INDEX idx_user_llm_keys_user ON user_llm_keys (user_id);

ALTER TABLE users DROP COLUMN llm_api_key_encrypted;
