from .base import Notifier, NotifyEvent
from .console import ConsoleNotifier
from .webhook import WebhookNotifier


def get_notifier(webhook_url: str | None = None) -> Notifier:
    """Webhook if a URL is given, else the console (dev) notifier."""
    if webhook_url:
        return WebhookNotifier(webhook_url)
    return ConsoleNotifier()


__all__ = ["Notifier", "NotifyEvent", "ConsoleNotifier", "WebhookNotifier", "get_notifier"]
