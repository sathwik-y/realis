"""Turn a semantic diff (and a docs-changed signal) into drift events for notification."""

from __future__ import annotations

from .models import Change, DriftEvent

_ENDPOINT_EVENT = {"ADDED_ENDPOINT": "ENDPOINT_ADDED", "REMOVED_ENDPOINT": "ENDPOINT_REMOVED"}


def drift_events(changes: list[Change], doc_changed: bool = False) -> list[DriftEvent]:
    events = [
        DriftEvent(
            event_type=_ENDPOINT_EVENT.get(c.kind, "BEHAVIOR_CHANGED"),
            endpoint_key=c.endpoint_key,
            summary=c.detail,
            breaking=c.breaking,
            semver_impact=c.semver_impact,
        )
        for c in changes
    ]
    if doc_changed:
        events.append(
            DriftEvent("DOCS_CHANGED", None, "documentation content changed", False, "NONE")
        )
    return events
