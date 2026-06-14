from ...config import Settings, get_settings
from .base import LLMClient, LLMUsage
from .fake import FakeLLMClient


def get_llm(settings: Settings | None = None) -> LLMClient:
    s = settings or get_settings()
    if s.llm_provider == "gemini":
        from .gemini import GeminiLLMClient

        return GeminiLLMClient(
            api_keys=s.gemini_key_list(),
            model_smart=s.llm_model_smart,
            model_fast=s.llm_model_fast,
        )
    return FakeLLMClient()


__all__ = ["LLMClient", "LLMUsage", "FakeLLMClient", "get_llm"]
