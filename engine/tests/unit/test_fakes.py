import math

import pytest

from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient


async def test_fake_llm_returns_scripted_responses_in_order():
    client = FakeLLMClient(responses=[{"a": 1}, {"b": 2}])
    r1, usage = await client.generate_json(system="s", prompt="p", schema={})
    r2, _ = await client.generate_json(system="s", prompt="p", schema={})
    assert r1 == {"a": 1}
    assert r2 == {"b": 2}
    assert len(client.calls) == 2
    assert usage.cost_usd > 0


async def test_fake_llm_handler_used():
    client = FakeLLMClient(handler=lambda system, prompt, schema, tier: {"echo": prompt})
    result, _ = await client.generate_json(system="s", prompt="hi", schema={})
    assert result == {"echo": "hi"}


async def test_fake_llm_exhausted_raises():
    client = FakeLLMClient(responses=[])
    with pytest.raises(RuntimeError):
        await client.generate_json(system="", prompt="", schema={})


async def test_fake_embeddings_deterministic_and_unit_length():
    client = FakeEmbeddingClient(dim=64)
    (v1,) = await client.embed(["hello"])
    (v2,) = await client.embed(["hello"])
    assert v1 == v2
    assert len(v1) == 64
    assert math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0, abs_tol=1e-6)


async def test_fake_embeddings_differ_by_text():
    client = FakeEmbeddingClient(dim=64)
    (a,) = await client.embed(["x"])
    (b,) = await client.embed(["y"])
    assert a != b
