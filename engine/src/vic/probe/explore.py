"""Bounded exploration. When the happy path drifts, probe edge-case variants to characterize the
real behavior — capped by a probe count and the run Budget.
"""

from __future__ import annotations

from ..core.budget import Budget
from ..core.errors import BudgetExceeded
from .executor import ProbeExecutor
from .models import ProbeRequest, ProbeResponse


async def explore(
    *,
    variations: list[ProbeRequest],
    executor: ProbeExecutor,
    budget: Budget | None = None,
    max_probes: int = 20,
) -> list[tuple[ProbeRequest, ProbeResponse]]:
    results: list[tuple[ProbeRequest, ProbeResponse]] = []
    for req in variations[:max_probes]:
        if budget is not None:
            if budget.remaining_probes is not None and budget.remaining_probes <= 0:
                break
            try:
                budget.charge_probe()
            except BudgetExceeded:
                break
        results.append((req, await executor.execute(req)))
    return results
