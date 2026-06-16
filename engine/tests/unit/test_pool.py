"""PooledLLMClient round-robins across its clients and fails over on error."""

import pytest

from vic.adapters.llm.base import LLMClient, LLMUsage
from vic.adapters.llm.pool import PooledLLMClient


class _Stub(LLMClient):
    def __init__(self, name: str, *, fail: bool = False) -> None:
        self.name = name
        self.fail = fail
        self.calls = 0

    async def generate_json(self, *, system, prompt, schema, tier="smart"):
        self.calls += 1
        if self.fail:
            raise RuntimeError(f"{self.name} unavailable")
        return {"who": self.name}, LLMUsage(0, 0, 0.0)


async def test_pool_round_robins_across_clients():
    a, b = _Stub("a"), _Stub("b")
    pool = PooledLLMClient([a, b])
    out = []
    for _ in range(3):
        r, _u = await pool.generate_json(system="", prompt="", schema={})
        out.append(r["who"])
    assert out == ["a", "b", "a"]


async def test_pool_fails_over_to_next_on_error():
    bad, good = _Stub("bad", fail=True), _Stub("good")
    pool = PooledLLMClient([bad, good])
    r, _u = await pool.generate_json(system="", prompt="", schema={})
    assert r["who"] == "good"
    assert bad.calls == 1 and good.calls == 1


async def test_pool_raises_when_all_clients_fail():
    pool = PooledLLMClient([_Stub("x", fail=True), _Stub("y", fail=True)])
    with pytest.raises(RuntimeError):
        await pool.generate_json(system="", prompt="", schema={})


def test_pool_requires_at_least_one_client():
    with pytest.raises(ValueError):
        PooledLLMClient([])
