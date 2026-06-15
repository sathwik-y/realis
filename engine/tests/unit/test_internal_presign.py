"""The engine presigns blob downloads so the control plane can serve direct URLs without its own
S3 client. Presigning is local (no network), so this stays a fast unit test.
"""

import httpx

from vic.app import app


async def test_presign_returns_a_url_for_the_key():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://engine") as client:
        resp = await client.post("/internal/presign", json={"key": "artifacts/run-1/bundle.zip"})
    assert resp.status_code == 200
    url = resp.json()["url"]
    assert url.startswith("http")
    assert "bundle.zip" in url
