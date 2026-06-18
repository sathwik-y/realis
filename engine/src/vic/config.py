"""Runtime configuration, read from environment variables.

Every cloud touchpoint is selected here so the rest of the code never branches on environment.
Defaults are the local docker-compose stack.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Database ---
    database_url: str = "postgresql+asyncpg://vic:vic_dev_pw@localhost:5432/vic"

    # --- Queue ---
    redis_url: str = "redis://localhost:6379/0"
    queue_stream: str = "vic:jobs"
    queue_group: str = "engine"
    queue_consumer: str = "engine-1"

    # --- Object storage (S3 / MinIO) ---
    s3_endpoint: str = "http://localhost:9000"
    # Endpoint used to sign download URLs handed to the browser. Locally the engine reaches MinIO
    # at the internal docker host (s3_endpoint=http://minio:9000) but the browser needs
    # http://localhost:9000. Unset (prod S3) → sign against s3_endpoint.
    s3_public_endpoint: str | None = None
    s3_region: str = "us-east-1"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "vic-artifacts"

    # --- Crypto ---
    master_key: str = ""  # base64 of 32 bytes; required for credential decryption

    # --- LLM ---
    llm_provider: Literal["fake", "gemini"] = "fake"
    # Bring-your-own-key: paste one key (Gemini / Anthropic / OpenAI); provider auto-detected.
    llm_api_key: str = ""
    gemini_api_key: str = ""
    gemini_api_keys: str = ""  # optional comma-separated list for rotation across keys
    # Default to flash, not pro — gemini-2.5-pro is limit:0 on the free tier.
    llm_model_smart: str = "gemini-2.5-flash"
    llm_model_fast: str = "gemini-2.5-flash"
    # Per-provider model overrides for BYO keys (these defaults match the client baked-ins).
    anthropic_model_smart: str = "claude-opus-4-8"
    anthropic_model_fast: str = "claude-haiku-4-5"
    openai_model_smart: str = "gpt-5.5"
    openai_model_fast: str = "gpt-5.4-mini"

    def gemini_key_list(self) -> list[str]:
        raw = self.gemini_api_keys or self.gemini_api_key
        return [k.strip() for k in raw.split(",") if k.strip()]

    # --- Embeddings ---
    embedding_provider: Literal["fake", "gemini"] = "fake"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 1536

    # --- Attestation signing (Ed25519 private key, base64 raw 32 bytes; empty = ephemeral) ---
    attestation_key: str = ""

    # --- Branding ---
    app_name: str = "Veritas (placeholder)"

    # --- Worker ---
    poll_block_ms: int = Field(default=5000, description="Redis Streams blocking read timeout")

    # --- Scheduled reruns (no user confirmation step, so budget comes from these ceilings) ---
    scheduled_max_usd: float = 5.0
    scheduled_max_probes: int = 200

    # --- Crawl breadth (how far the docs crawl follows links from the entry page) ---
    crawl_max_depth: int = 1
    crawl_max_pages: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()
