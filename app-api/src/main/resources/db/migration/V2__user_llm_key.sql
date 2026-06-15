-- Per-user bring-your-own LLM API key (Gemini / Anthropic / OpenAI), encrypted at rest with the
-- same envelope scheme as sandbox credentials (AAD = the owning user's id). Never returned by the API.
ALTER TABLE users ADD COLUMN llm_api_key_encrypted BYTEA;
