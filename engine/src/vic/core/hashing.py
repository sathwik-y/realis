"""Tamper-evident hash chain for the probe audit log.

Each probe_results row stores entry_hash = sha256(canonical(request, response) + prev_entry_hash).
Re-deriving the chain and comparing detects any after-the-fact edit to probe history.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def entry_hash(prev_entry_hash: str | None, request: Any, response: Any) -> str:
    payload = _canonical({"request": request, "response": response})
    material = (prev_entry_hash or "") + payload
    return hashlib.sha256(material.encode("utf-8")).hexdigest()
