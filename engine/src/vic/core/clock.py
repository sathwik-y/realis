"""Injectable clock — tests can freeze time; production uses the real one."""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC)
