"""Redaction is deterministic; screening is a FakeLLM-driven allow/deny gate. Both guard what
makes it into the public index.
"""

from vic.adapters.llm.fake import FakeLLMClient
from vic.public.moderation import redact, screen


def test_redact_strips_emails_keys_and_bearer_tokens():
    text = ("Reach a.b+x@example.com with key sk_live_ABCDEFGH12345678 "
            "and header Authorization: Bearer abc.DEF-123ghi")
    out = redact(text)
    assert "a.b+x@example.com" not in out
    assert "sk_live_ABCDEFGH12345678" not in out
    assert "abc.DEF-123ghi" not in out
    assert "<redacted" in out


def test_redact_leaves_ordinary_prose_untouched():
    text = "Field `id` is documented as an integer but the API returns a string."
    assert redact(text) == text


async def test_screen_allows_clean_and_denies_flagged():
    allow = FakeLLMClient(handler=lambda s, p, sc, t: {"allow": True, "reason": "factual"})
    deny = FakeLLMClient(handler=lambda s, p, sc, t: {"allow": False, "reason": "defamatory"})
    assert (await screen(allow, claim="x", observed="y")).allowed is True
    assert (await screen(deny, claim="x", observed="y")).allowed is False


async def test_screen_defaults_to_deny_when_model_is_silent():
    silent = FakeLLMClient(handler=lambda s, p, sc, t: {})
    assert (await screen(silent, claim="x", observed="y")).allowed is False
