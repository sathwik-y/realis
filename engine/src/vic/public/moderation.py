"""Moderation for the public index.

`redact` is a deterministic scrub of anything that could leak a credential or PII (emails, bearer
tokens, prefixed API keys, long opaque tokens). `screen` is an LLM gate that refuses to publish a
finding phrased as defamation rather than a factual docs-vs-reality discrepancy; it defaults to
deny so a silent or malformed model response never lets something through.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..adapters.llm.base import LLMClient

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+")
_PREFIXED_KEY = re.compile(
    r"\b(?:sk|pk|rk|api|key|token|ghp|gho|xox[bapr])[_-][A-Za-z0-9_-]{6,}\b"
)
_LONG_TOKEN = re.compile(r"\b[A-Za-z0-9]{32,}\b")


def redact(text: str | None) -> str | None:
    if not text:
        return text
    out = _EMAIL.sub("<redacted-email>", text)
    out = _BEARER.sub("Bearer <redacted>", out)
    out = _PREFIXED_KEY.sub("<redacted-key>", out)
    out = _LONG_TOKEN.sub("<redacted-token>", out)
    return out


@dataclass
class ScreenResult:
    allowed: bool
    reason: str


_SCREEN_SCHEMA = {
    "type": "object",
    "properties": {
        "allow": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["allow"],
}

_SCREEN_SYSTEM = (
    "You are a moderation gate for a public API-accuracy index. Allow a finding only if it is a "
    "neutral, factual statement of a discrepancy between an API's documentation and its observed "
    "behavior. Deny anything defamatory, accusatory, speculative about intent, or containing "
    "secrets/PII. When unsure, deny."
)


async def screen(llm: LLMClient, *, claim: str | None, observed: str | None) -> ScreenResult:
    prompt = (
        f"Claim in docs: {claim or ''}\nObserved reality: {observed or ''}\n"
        "May this be published?"
    )
    result, _ = await llm.generate_json(
        system=_SCREEN_SYSTEM, prompt=prompt, schema=_SCREEN_SCHEMA, tier="fast"
    )
    return ScreenResult(allowed=bool(result.get("allow", False)), reason=result.get("reason", ""))
