"""Diff/drift data shapes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Change:
    kind: str            # ADDED_ENDPOINT, REMOVED_ENDPOINT, ADDED_REQUIRED_PARAM, ...
    endpoint_key: str
    detail: str
    breaking: bool
    semver_impact: str   # MAJOR | MINOR | PATCH


@dataclass
class DriftEvent:
    event_type: str      # DOCS_CHANGED | BEHAVIOR_CHANGED | ENDPOINT_REMOVED | ENDPOINT_ADDED
    endpoint_key: str | None
    summary: str
    breaking: bool
    semver_impact: str
