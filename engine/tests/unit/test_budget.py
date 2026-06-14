import pytest

from vic.core.budget import Budget
from vic.core.errors import BudgetExceeded


def test_charges_accumulate():
    b = Budget(max_usd=1.0, max_probes=10)
    b.charge_llm(0.3)
    b.charge_probe(0.1)
    assert b.spent_usd == pytest.approx(0.4)
    assert b.probe_count == 1
    assert b.remaining_usd == pytest.approx(0.6)
    assert b.remaining_probes == 9


def test_llm_over_budget_raises_and_leaves_state_intact():
    b = Budget(max_usd=0.5)
    b.charge_llm(0.4)
    with pytest.raises(BudgetExceeded):
        b.charge_llm(0.2)
    assert b.spent_usd == pytest.approx(0.4)


def test_probe_count_ceiling():
    b = Budget(max_probes=2)
    b.charge_probe()
    b.charge_probe()
    with pytest.raises(BudgetExceeded):
        b.charge_probe()
    assert b.probe_count == 2


def test_unlimited_when_ceilings_none():
    b = Budget()
    for _ in range(100):
        b.charge_probe(0.01)
        b.charge_llm(0.01)
    assert b.remaining_usd is None
    assert b.remaining_probes is None


def test_breakdown_shape():
    b = Budget(max_usd=5)
    b.charge_llm(1.0)
    b.charge_probe(0.5)
    bd = b.breakdown()
    assert bd == {"llm_usd": 1.0, "transit_usd": 0.5, "total_usd": 1.5, "probe_count": 1}


def test_negative_charge_rejected():
    with pytest.raises(ValueError):
        Budget(max_usd=1).charge_llm(-0.1)
