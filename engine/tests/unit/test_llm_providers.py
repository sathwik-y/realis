"""Bring-your-own-key multi-provider routing: a pasted key is mapped to the right client by
prefix, and structured-output schemas are hardened for Anthropic/OpenAI strictness.
"""

from vic.adapters.llm import detect_provider, get_llm
from vic.adapters.llm.anthropic import AnthropicLLMClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.adapters.llm.gemini import GeminiLLMClient
from vic.adapters.llm.openai import OpenAILLMClient
from vic.adapters.llm.structured import harden_schema
from vic.config import Settings


def test_detect_provider_by_prefix():
    assert detect_provider("sk-ant-api03-xxxx") == "anthropic"
    assert detect_provider("sk-proj-xxxx") == "openai"
    assert detect_provider("AIzaSyDxxxx") == "gemini"
    assert detect_provider("AQ.Ab8RN6xxxx") == "gemini"
    assert detect_provider("nonsense") == ""


def test_get_llm_routes_byok_key_to_provider():
    assert isinstance(get_llm(Settings(llm_api_key="sk-ant-api03-x")), AnthropicLLMClient)
    assert isinstance(get_llm(Settings(llm_api_key="sk-proj-x")), OpenAILLMClient)
    assert isinstance(get_llm(Settings(llm_api_key="AIzaSyD-x")), GeminiLLMClient)


def test_get_llm_falls_back_to_legacy_and_fake():
    assert isinstance(get_llm(Settings(llm_provider="fake")), FakeLLMClient)
    assert isinstance(
        get_llm(Settings(llm_provider="gemini", gemini_api_keys="AIzaSyD-x")), GeminiLLMClient
    )


def test_harden_schema_sets_additional_properties_recursively():
    schema = {
        "type": "object",
        "properties": {
            "endpoints": {
                "type": "array",
                "items": {"type": "object", "properties": {"path": {"type": "string"}}},
            },
            "name": {"type": "string"},
        },
        "required": ["name"],
    }
    out = harden_schema(schema)
    assert out["additionalProperties"] is False
    assert out["properties"]["endpoints"]["items"]["additionalProperties"] is False
    assert "additionalProperties" not in schema  # input not mutated
