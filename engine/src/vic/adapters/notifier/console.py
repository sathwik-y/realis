"""Console notifier — the dev default; writes events to the log."""

from __future__ import annotations

import logging

from .base import Notifier, NotifyEvent

_log = logging.getLogger("vic.notify")


class ConsoleNotifier(Notifier):
    async def notify(self, event: NotifyEvent) -> None:
        _log.info("[%s] %s — %s", event.kind, event.title, event.body)
