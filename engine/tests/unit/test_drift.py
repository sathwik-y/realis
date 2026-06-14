from vic.diffing.drift import drift_events
from vic.diffing.models import Change


def test_change_kinds_map_to_event_types():
    changes = [
        Change("ADDED_ENDPOINT", "GET /b", "new", False, "MINOR"),
        Change("REMOVED_ENDPOINT", "GET /a", "gone", True, "MAJOR"),
        Change("RESPONSE_FIELD_TYPE_CHANGED", "GET /c", "type changed", True, "MAJOR"),
    ]
    events = drift_events(changes)
    types = {e.event_type for e in events}
    assert types == {"ENDPOINT_ADDED", "ENDPOINT_REMOVED", "BEHAVIOR_CHANGED"}
    removed = next(e for e in events if e.event_type == "ENDPOINT_REMOVED")
    assert removed.breaking and removed.semver_impact == "MAJOR"


def test_docs_changed_appended():
    events = drift_events([], doc_changed=True)
    assert len(events) == 1
    assert events[0].event_type == "DOCS_CHANGED"
