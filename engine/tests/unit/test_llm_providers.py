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


def test_byok_gemini_splits_comma_separated_keys_for_rotation():
    # Pasting several Gemini keys (e.g. to spread free-tier limits) must rotate, like the
    # .env GEMINI_API_KEYS path — not be treated as one malformed key.
    client = get_llm(Settings(llm_api_key="AIzaOne, AIzaTwo,AIzaThree"))
    assert isinstance(client, GeminiLLMClient)
    assert len(client._clients) == 3
    # a single key still yields a single-client (no-op split).
    assert len(get_llm(Settings(llm_api_key="AIzaSolo"))._clients) == 1


def test_per_provider_model_overrides_are_applied():
    a = get_llm(Settings(llm_api_key="sk-ant-x", anthropic_model_smart="claude-sonnet-4-6"))
    assert a._models["smart"] == "claude-sonnet-4-6"
    o = get_llm(Settings(llm_api_key="sk-proj-x", openai_model_fast="gpt-5.4"))
    assert o._models["fast"] == "gpt-5.4"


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
