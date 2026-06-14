"""Shared codegen helpers for the Python-flavored emitters (SDK, MCP, tests)."""

from __future__ import annotations

import re

_PY_TYPES = {
    "string": "str", "integer": "int", "number": "float",
    "boolean": "bool", "array": "list", "object": "dict",
}


def san(name: str) -> str:
    """A safe Python identifier."""
    out = re.sub(r"\W", "_", name)
    return f"_{out}" if out and out[0].isdigit() else (out or "arg")


def py_type(t) -> str:
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        base = _PY_TYPES.get(non_null[0], "object") if non_null else "object"
        return f"{base} | None"
    return _PY_TYPES.get(t, "object")


def classname(op_id: str) -> str:
    return "".join(p.capitalize() for p in op_id.split("_")) + "Response"
