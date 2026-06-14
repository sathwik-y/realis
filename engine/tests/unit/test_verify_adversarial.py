from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.verify.adversarial import verify_findings
from vic.verify.models import Finding


def finding():
    return Finding("GET /x", "MAJOR", "SCHEMA_DRIFT_TYPE", "claim", "observed",
                   "fix", "exp", None, ["h"], [])


async def test_confirmed_when_skeptics_fail_to_refute():
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"refuted": False})
    out = await verify_findings([finding()], llm, Budget(max_usd=1), n=3)
    assert out[0].confirmed
    assert out[0].adversarial_votes["refuted"] == 0


async def test_rejected_when_majority_refute():
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"refuted": True})
    out = await verify_findings([finding()], llm, Budget(max_usd=1), n=3)
    assert not out[0].confirmed
    assert out[0].adversarial_votes["refuted"] == 3


async def test_budget_is_charged():
    budget = Budget(max_usd=1)
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"refuted": False})
    await verify_findings([finding()], llm, budget, n=3)
    assert budget.spent_usd > 0
