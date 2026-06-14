"""Adversarial finding verification (novel). For each finding, N independent skeptics are asked
to REFUTE it (defaulting to refuted=true when uncertain). A finding is confirmed only if a
majority fail to refute it — killing hallucinated findings before they're recorded.
"""

from __future__ import annotations

import asyncio

from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from .models import Finding

_SYSTEM = (
    "You are a skeptical API reviewer. Given a claimed discrepancy between documentation and "
    "observed behavior, try to REFUTE it. Could the finding be wrong, a misread, or innocently "
    "explainable? Be critical. If you are uncertain, default to refuted=true."
)
_SCHEMA = {
    "type": "object",
    "properties": {"refuted": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": ["refuted"],
}


def _prompt(f: Finding) -> str:
    return (
        f"Endpoint: {f.endpoint_key}\n"
        f"Documentation claims: {f.claim_in_docs}\n"
        f"Observed behavior: {f.observed_reality}\n"
        "Is this finding refuted?"
    )


async def _vote(llm: LLMClient, finding: Finding, budget: Budget | None) -> bool:
    data, usage = await llm.generate_json(
        system=_SYSTEM, prompt=_prompt(finding), schema=_SCHEMA, tier="fast"
    )
    if budget is not None:
        budget.charge_llm(usage.cost_usd)
    return bool(data.get("refuted", True))


async def verify_findings(
    findings: list[Finding], llm: LLMClient, budget: Budget | None = None, n: int = 3
) -> list[Finding]:
    for finding in findings:
        votes = await asyncio.gather(*[_vote(llm, finding, budget) for _ in range(n)])
        refuted = sum(1 for v in votes if v)
        finding.adversarial_votes = {"n": n, "refuted": refuted}
        finding.confirmed = refuted <= n // 2  # majority must NOT refute
    return findings
