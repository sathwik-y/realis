"""Safety classification. Heuristics give a baseline; the LLM may only *tighten* it, never
loosen — so a model mistake can't promote a dangerous endpoint to auto-runnable.
"""

from __future__ import annotations

from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from .models import SafetyClass

_RESTRICTIVENESS = {
    SafetyClass.SAFE_READ: 0,
    SafetyClass.WRITE_REVERSIBLE: 1,
    SafetyClass.WRITE_IRREVERSIBLE: 2,
    SafetyClass.DESTRUCTIVE: 3,
    SafetyClass.UNKNOWN: 4,
}
_IRREVERSIBLE_KEYWORDS = (
    "send", "email", "charge", "payment", "pay", "webhook", "notify",
    "invoice", "refund", "sms", "publish", "deploy", "transfer",
)
_SYSTEM = (
    "Classify the safety of calling this API endpoint. Reply with one of: "
    "SAFE_READ, WRITE_REVERSIBLE, WRITE_IRREVERSIBLE, DESTRUCTIVE, UNKNOWN."
)
_SCHEMA = {
    "type": "object",
    "properties": {"safety_class": {"type": "string"}},
    "required": ["safety_class"],
}


def classify_heuristic(endpoint, methods_for_path: set[str]) -> SafetyClass:
    method = endpoint.method.upper()
    text = f"{endpoint.path} {endpoint.summary}".lower()
    if method == "GET" or method == "HEAD":
        return SafetyClass.SAFE_READ
    if method == "DELETE":
        return SafetyClass.DESTRUCTIVE
    if method in ("POST", "PUT", "PATCH"):
        if any(k in text for k in _IRREVERSIBLE_KEYWORDS):
            return SafetyClass.WRITE_IRREVERSIBLE
        return (
            SafetyClass.WRITE_REVERSIBLE
            if "DELETE" in {m.upper() for m in methods_for_path}
            else SafetyClass.WRITE_IRREVERSIBLE
        )
    return SafetyClass.UNKNOWN


def more_restrictive(a: SafetyClass, b: SafetyClass) -> SafetyClass:
    return a if _RESTRICTIVENESS[a] >= _RESTRICTIVENESS[b] else b


async def classify(
    endpoint, methods_for_path: set[str], llm: LLMClient | None = None, budget: Budget | None = None
) -> SafetyClass:
    base = classify_heuristic(endpoint, methods_for_path)
    if llm is None:
        return base
    prompt = f"{endpoint.method} {endpoint.path}\nSummary: {endpoint.summary}"
    data, usage = await llm.generate_json(
        system=_SYSTEM, prompt=prompt, schema=_SCHEMA, tier="fast"
    )
    if budget is not None:
        budget.charge_llm(usage.cost_usd)
    try:
        llm_class = SafetyClass(data.get("safety_class", "UNKNOWN"))
    except ValueError:
        llm_class = SafetyClass.UNKNOWN
    return more_restrictive(base, llm_class)
