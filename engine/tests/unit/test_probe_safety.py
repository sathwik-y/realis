from types import SimpleNamespace

from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.probe.models import SafetyClass
from vic.probe.safety import classify, classify_heuristic, more_restrictive


def ep(method, path, summary=""):
    return SimpleNamespace(method=method, path=path, summary=summary)


def test_get_is_safe_read():
    assert classify_heuristic(ep("GET", "/users"), set()) == SafetyClass.SAFE_READ


def test_delete_is_destructive():
    assert classify_heuristic(ep("DELETE", "/users/{id}"), set()) == SafetyClass.DESTRUCTIVE


def test_post_reversible_when_delete_exists():
    got = classify_heuristic(ep("POST", "/users"), {"POST", "DELETE"})
    assert got == SafetyClass.WRITE_REVERSIBLE


def test_post_irreversible_without_delete():
    assert classify_heuristic(ep("POST", "/users"), {"POST"}) == SafetyClass.WRITE_IRREVERSIBLE


def test_irreversible_keyword_overrides():
    got = classify_heuristic(ep("POST", "/emails/send", "Send an email"), {"POST", "DELETE"})
    assert got == SafetyClass.WRITE_IRREVERSIBLE


def test_more_restrictive_picks_riskier():
    got = more_restrictive(SafetyClass.SAFE_READ, SafetyClass.DESTRUCTIVE)
    assert got == SafetyClass.DESTRUCTIVE


async def test_llm_can_only_tighten():
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"safety_class": "DESTRUCTIVE"})
    got = await classify(ep("GET", "/users/purge"), set(), llm=llm, budget=Budget(max_usd=1))
    assert got == SafetyClass.DESTRUCTIVE


async def test_llm_cannot_loosen():
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"safety_class": "SAFE_READ"})
    got = await classify(ep("DELETE", "/users/{id}"), set(), llm=llm, budget=Budget(max_usd=1))
    assert got == SafetyClass.DESTRUCTIVE
