"""Auto-SemVer (novel). Maps a change set to the correct SDK version bump."""

from __future__ import annotations

from .models import Change

_RANK = {"MAJOR": 3, "MINOR": 2, "PATCH": 1, "NONE": 0}


def overall_bump(changes: list[Change]) -> str:
    if not changes:
        return "NONE"
    return max((c.semver_impact for c in changes), key=lambda s: _RANK[s])


def next_version(current: str, bump: str) -> str:
    parts = (current or "0.0.0").split(".")
    try:
        major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    except (ValueError, IndexError):
        major, minor, patch = 0, 0, 0
    bump = bump.upper()
    if bump == "MAJOR":
        return f"{major + 1}.0.0"
    if bump == "MINOR":
        return f"{major}.{minor + 1}.0"
    if bump == "PATCH":
        return f"{major}.{minor}.{patch + 1}"
    return current or "0.0.0"
