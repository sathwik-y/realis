"""Injectable clock — tests can freeze time; production uses the real one."""

from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
