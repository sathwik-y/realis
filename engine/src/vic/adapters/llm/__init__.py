from ...config import Settings, get_settings
from .base import LLMClient, LLMUsage
from .fake import FakeLLMClient


def detect_provider(key: str) -> str:
    """Map a pasted API key to its provider by prefix (empty string if unrecognized)."""
    k = key.strip()
    if k.startswith("sk-ant-"):
        return "anthropic"
    if k.startswith(("AIza", "AQ.")):
        return "gemini"
    if k.startswith("sk-"):
        return "openai"
    return ""


def build_client(provider: str, key: str, model: str) -> LLMClient:
    """Build a single-key client for one active user key. One model per key, so the smart and
    fast tiers both map to it."""
    if provider == "anthropic":
        from .anthropic import AnthropicLLMClient

        return AnthropicLLMClient(api_keys=[key], model_smart=model, model_fast=model)
    if provider == "openai":
        from .openai import OpenAILLMClient

        return OpenAILLMClient(api_keys=[key], model_smart=model, model_fast=model)
    if provider == "gemini":
        from .gemini import GeminiLLMClient

        return GeminiLLMClient(api_keys=[key], model_smart=model, model_fast=model)
    raise ValueError(f"unknown LLM provider {provider!r}")


def get_llm(settings: Settings | None = None) -> LLMClient:
    s = settings or get_settings()

    # Bring-your-own-key: a single pasted key, provider auto-detected from its prefix.
    key = (getattr(s, "llm_api_key", "") or "").strip()
    if key:
        provider = detect_provider(key)
        if provider == "anthropic":
            from .anthropic import AnthropicLLMClient

            return AnthropicLLMClient(
                api_keys=[key],
                model_smart=s.anthropic_model_smart,
                model_fast=s.anthropic_model_fast,
            )
        if provider == "openai":
            from .openai import OpenAILLMClient

            return OpenAILLMClient(
                api_keys=[key],
                model_smart=s.openai_model_smart,
                model_fast=s.openai_model_fast,
            )
        if provider == "gemini":
            from .gemini import GeminiLLMClient

            # Allow several comma-separated Gemini keys to rotate across free-tier limits,
            # matching the .env GEMINI_API_KEYS path.
            keys = [k.strip() for k in key.split(",") if k.strip()]
            return GeminiLLMClient(
                api_keys=keys, model_smart=s.llm_model_smart, model_fast=s.llm_model_fast
            )
        raise ValueError("unrecognized LLM API key prefix (expected sk-ant-, sk-, AIza, or AQ.)")

    # Legacy/local path: explicit provider + the multi-key Gemini free-tier rotation.
    if s.llm_provider == "gemini":
        from .gemini import GeminiLLMClient

        return GeminiLLMClient(
            api_keys=s.gemini_key_list(),
            model_smart=s.llm_model_smart,
            model_fast=s.llm_model_fast,
        )
    return FakeLLMClient()


__all__ = [
    "LLMClient",
    "LLMUsage",
    "FakeLLMClient",
    "get_llm",
    "build_client",
    "detect_provider",
]
