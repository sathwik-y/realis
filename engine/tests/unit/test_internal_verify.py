"""The engine's /internal/verify-attestation route is the canonical verifier the Java control
plane delegates to: a genuine bundle verifies, a tampered one does not.
"""

import httpx

from vic.app import app
from vic.emit.attestation import build_attestation, generate_signing_key
from vic.probe.cassette import Cassette


def _bundle_files() -> dict:
    cassette_json = Cassette(
        method="GET", url="http://vendor/users", request_headers={}, request_body=None,
        response_status=200, response_body={"id": "u_1"},
        expected_fields=[{"name": "id", "type": "integer", "nullable": False}],
        assertion={"outcome": "SCHEMA_DRIFT_TYPE", "drifts": []},
    ).to_json()

    class _F:
        endpoint_key = "GET /users"
        outcome = "SCHEMA_DRIFT_TYPE"
        severity = "MAJOR"
        claim_in_docs = "id is an integer"
        observed_reality = "id is a string"

    files = build_attestation(_F(), cassette_json, generate_signing_key())
    return {k: (v.decode() if isinstance(v, bytes) else v) for k, v in files.items()}


async def _post(files: dict) -> dict:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://engine") as client:
        resp = await client.post("/internal/verify-attestation", json=files)
    return resp.json()


async def test_genuine_bundle_verifies():
    assert (await _post(_bundle_files()))["valid"] is True


async def test_tampered_bundle_fails():
    files = _bundle_files()
    files["signature.txt"] = "AAAA" + files["signature.txt"][4:]  # corrupt the signature
    assert (await _post(files))["valid"] is False
