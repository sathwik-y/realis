"""Shared helper for structured JSON output across providers.

Anthropic structured outputs require ``additionalProperties: false`` on every object, and OpenAI's
json_schema mode behaves better with it too. ``harden_schema`` adds it recursively without mutating
the caller's schema.
"""

from __future__ import annotations

import copy


def harden_schema(schema: dict) -> dict:
    """Return a deep copy with ``additionalProperties: false`` on every object node."""
    return _harden(copy.deepcopy(schema))


def _harden(node):
    if isinstance(node, dict):
        if node.get("type") == "object" or "properties" in node:
            node.setdefault("additionalProperties", False)
        for value in node.values():
            _harden(value)
    elif isinstance(node, list):
        for item in node:
            _harden(item)
    return node
