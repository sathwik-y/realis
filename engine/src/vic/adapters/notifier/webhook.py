"""Webhook notifier — POSTs the event as JSON to a user-configured URL."""

from __future__ import annotations

import httpx

from .base import Notifier, NotifyEvent


class WebhookNotifier(Notifier):
    def __init__(self, url: str, timeout_s: float = 10.0) -> None:
        self._url = url
        self._timeout = timeout_s

    async def notify(self, event: NotifyEvent) -> None:
        payload = {
            "kind": event.kind,
            "title": event.title,
            "body": event.body,
            "data": event.data,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            await client.post(self._url, json=payload)
