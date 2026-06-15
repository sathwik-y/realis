"""The engine exposes embeddings to the (LLM-free) Java control plane over a tiny internal route,
and registers the PUBLISH_FINDING handler so promote-to-public jobs are consumed.
"""

import httpx

from vic.app import app, build_handlers
from vic.config import Settings


async def test_internal_embed_returns_a_query_vector():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://engine") as client:
        resp = await client.post("/internal/embed", json={"text": "GET /users id type drift"})
    assert resp.status_code == 200
    vec = resp.json()["embedding"]
    assert len(vec) == 1536
    assert all(isinstance(x, (int, float)) for x in vec)


def test_publish_finding_handler_is_registered():
    handlers = build_handlers(Settings())
    assert "PUBLISH_FINDING" in handlers
    assert "RUN_PIPELINE" in handlers
    assert "SCHEDULED_RERUN" in handlers
