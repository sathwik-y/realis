"""Probe the orchestrator against an in-process fake vendor (httpx ASGITransport, no network).
The vendor's responses deliberately contradict the inferred schema, so drift findings appear.
"""

import uuid

import httpx
import pytest
from fastapi import FastAPI, Header, HTTPException

from vic.core.budget import Budget
from vic.inference.models import FieldCandidate, InferredEndpoint
from vic.probe.audit import ProbeAuditor
from vic.probe.executor import ProbeExecutor
from vic.probe.orchestrator import ProbeOrchestrator


def _fake_vendor() -> FastAPI:
    app = FastAPI()

    @app.get("/users")
    def list_users():  # docs say id is integer; vendor returns string
        return [{"id": "u_1", "email": "a@b.com"}, {"id": "u_2", "email": "c@d.com"}]

    @app.get("/users/{uid}")
    def get_user(uid: str):  # docs say created is a string; vendor returns null
        return {"id": uid, "email": "x@y.com", "created": None}

    @app.post("/users")
    def create_user():
        return {"id": "u_99"}

    @app.delete("/users/{uid}")
    def delete_user(uid: str):
        return {"deleted": True}

    @app.get("/secure")
    def secure(authorization: str | None = Header(None)):
        if not authorization:
            raise HTTPException(status_code=401)
        return {"ok": True}

    return app


def ep(method, path, resp_fields=None):
    return InferredEndpoint(method, path, "", [], [], resp_fields or [], [], confidence=0.5)


@pytest.fixture
def orch():
    executor = ProbeExecutor(
        allowed_hosts={"vendor.test"}, transport=httpx.ASGITransport(app=_fake_vendor())
    )
    return ProbeOrchestrator(executor=executor, base_url="http://vendor.test")


async def test_safe_read_detects_type_drift(orch):
    e = ep("GET", "/users", [FieldCandidate("id", "integer"), FieldCandidate("email", "string")])
    res = await orch.probe_endpoint(
        endpoint=e, methods_for_path={"GET", "POST", "DELETE"}, auth_type="UNKNOWN",
        credential=None, run_id=uuid.uuid4(), policy="READ_ONLY",
        budget=Budget(max_usd=5, max_probes=20), auditor=ProbeAuditor())
    assert res.ran
    assert res.safety_class == "SAFE_READ"
    assert res.records[0].outcome == "SCHEMA_DRIFT_TYPE"


async def test_write_blocked_under_read_only(orch):
    e = ep("POST", "/users", [FieldCandidate("id", "string")])
    res = await orch.probe_endpoint(
        endpoint=e, methods_for_path={"GET", "POST", "DELETE"}, auth_type="UNKNOWN",
        credential=None, run_id=uuid.uuid4(), policy="READ_ONLY",
        budget=Budget(max_usd=5, max_probes=20), auditor=ProbeAuditor())
    assert not res.ran
    assert res.safety_class == "WRITE_REVERSIBLE"
    assert res.records == []


async def test_destructive_never_auto_runs(orch):
    e = ep("DELETE", "/users/{uid}")
    res = await orch.probe_endpoint(
        endpoint=e, methods_for_path={"GET", "POST", "DELETE"}, auth_type="UNKNOWN",
        credential=None, run_id=uuid.uuid4(), policy="READ_ONLY",
        budget=Budget(max_usd=5), auditor=ProbeAuditor())
    assert not res.ran
    assert res.safety_class == "DESTRUCTIVE"


async def test_secure_endpoint_flags_auth(orch):
    e = ep("GET", "/secure", [FieldCandidate("ok", "boolean")])
    res = await orch.probe_endpoint(
        endpoint=e, methods_for_path={"GET"}, auth_type="UNKNOWN", credential=None,
        run_id=uuid.uuid4(), policy="READ_ONLY", budget=Budget(max_usd=5), auditor=ProbeAuditor())
    assert res.records[0].outcome == "AUTH_REQUIRED_BUT_UNDOCUMENTED"


async def test_probe_run_harvests_ids_and_finds_nullable_drift(orch):
    endpoints = [
        ep("GET", "/users", [FieldCandidate("id", "string"), FieldCandidate("email", "string")]),
        ep("GET", "/users/{uid}", [
            FieldCandidate("id", "string"),
            FieldCandidate("email", "string"),
            FieldCandidate("created", "string"),  # vendor returns null
        ]),
    ]
    budget = Budget(max_usd=5, max_probes=50)
    results = await orch.probe_run(
        endpoints=endpoints, auth_type="UNKNOWN", credential=None, run_id=uuid.uuid4(),
        policy_of=lambda e: "READ_ONLY", budget=budget)
    by_key = {r.endpoint_key: r for r in results}

    assert by_key["GET /users"].records[0].outcome == "MATCH"
    detail = by_key["GET /users/{uid}"]
    assert detail.ran  # harvested a real id from the collection
    assert detail.records[0].outcome == "SCHEMA_DRIFT_NULLABLE"
