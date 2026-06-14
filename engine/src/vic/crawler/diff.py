"""Structural diff between two crawls — which doc pages were added, removed, or changed."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StructuralDiff:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.removed or self.changed)


def structural_diff(prev: dict[str, str], curr: dict[str, str]) -> StructuralDiff:
    """`prev`/`curr` are {url: content_hash}. Deterministic, order-independent."""
    diff = StructuralDiff()
    prev_urls, curr_urls = set(prev), set(curr)
    diff.added = sorted(curr_urls - prev_urls)
    diff.removed = sorted(prev_urls - curr_urls)
    for url in sorted(curr_urls & prev_urls):
        (diff.changed if prev[url] != curr[url] else diff.unchanged).append(url)
    return diff
