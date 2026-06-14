"""Notification interface — drift events and run completions go out here."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class NotifyEvent:
    kind: str            # e.g. "DRIFT", "RUN_COMPLETED", "CLEANUP_FAILED"
    title: str
    body: str
    data: dict = field(default_factory=dict)


class Notifier(ABC):
    @abstractmethod
    async def notify(self, event: NotifyEvent) -> None: ...
