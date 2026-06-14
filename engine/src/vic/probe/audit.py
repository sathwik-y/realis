"""Tamper-evident probe audit chain. Each probe hashes the prior entry, so any later edit to
probe history breaks verification.
"""

from __future__ import annotations

from ..core.hashing import entry_hash


class ProbeAuditor:
    def __init__(self, genesis: str | None = None) -> None:
        self._prev = genesis

    def record(self, request: dict, response: dict) -> tuple[str | None, str]:
        current = entry_hash(self._prev, request, response)
        prev = self._prev
        self._prev = current
        return prev, current


def verify_chain(entries: list[dict]) -> bool:
    """Each entry: {request, response, prev_entry_hash, entry_hash}. Checks hashes + linkage."""
    for i, e in enumerate(entries):
        if entry_hash(e.get("prev_entry_hash"), e["request"], e["response"]) != e["entry_hash"]:
            return False
        if i > 0 and e.get("prev_entry_hash") != entries[i - 1]["entry_hash"]:
            return False
    return True
