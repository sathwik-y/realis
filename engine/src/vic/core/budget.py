"""Budget governor — a hard, enforced ceiling on a run's spend and probe count.

Every LLM call and every probe call charges against a Budget. When a ceiling is crossed the
charge raises BudgetExceeded; the orchestrator catches it, stops further work, and marks the
run PARTIAL. The governor deals only in dollars and probe counts — it does not know about
tokens; the LLM client converts tokens to a dollar cost and charges that.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import BudgetExceeded


@dataclass
class Budget:
    """`None` on a ceiling means unlimited."""

    max_usd: float | None = None
    max_probes: int | None = None
    llm_usd: float = field(default=0.0)
    transit_usd: float = field(default=0.0)
    probe_count: int = field(default=0)

    @property
    def spent_usd(self) -> float:
        return round(self.llm_usd + self.transit_usd, 6)

    @property
    def remaining_usd(self) -> float | None:
        return None if self.max_usd is None else round(self.max_usd - self.spent_usd, 6)

    @property
    def remaining_probes(self) -> int | None:
        return None if self.max_probes is None else self.max_probes - self.probe_count

    def charge_llm(self, cost_usd: float) -> None:
        if cost_usd < 0:
            raise ValueError("cost_usd must be non-negative")
        if self.max_usd is not None and self.spent_usd + cost_usd > self.max_usd:
            raise BudgetExceeded(
                f"LLM charge ${cost_usd:.4f} would exceed budget ${self.max_usd:.2f} "
                f"(already spent ${self.spent_usd:.4f})"
            )
        self.llm_usd = round(self.llm_usd + cost_usd, 6)

    def charge_probe(self, transit_usd: float = 0.0) -> None:
        if self.max_probes is not None and self.probe_count + 1 > self.max_probes:
            raise BudgetExceeded(
                f"probe #{self.probe_count + 1} would exceed max_probes={self.max_probes}"
            )
        if self.max_usd is not None and self.spent_usd + transit_usd > self.max_usd:
            raise BudgetExceeded(
                f"probe transit ${transit_usd:.4f} would exceed budget ${self.max_usd:.2f}"
            )
        self.probe_count += 1
        self.transit_usd = round(self.transit_usd + transit_usd, 6)

    def breakdown(self) -> dict[str, float | int]:
        return {
            "llm_usd": self.llm_usd,
            "transit_usd": self.transit_usd,
            "total_usd": self.spent_usd,
            "probe_count": self.probe_count,
        }
