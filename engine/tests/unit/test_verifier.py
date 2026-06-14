"""End-to-end verification: probe results → status/confidence + adversarially-verified findings
+ a corrected spec.
"""

from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.inference.models import FieldCandidate, InferredEndpoint
from vic.probe.models import ProbeEndpointResult, ProbeRecord
from vic.verify.verifier import Verifier


def endpoint():
    return InferredEndpoint(
        "GET", "/users", "List", [], [], [FieldCandidate("id", "integer")], [], confidence=0.6
    )


def probe_result_with_type_drift():
    record = ProbeRecord(
        endpoint_key="GET /users", attempt_number=1, request={}, response={}, latency_ms=10,
        outcome="SCHEMA_DRIFT_TYPE",
        drifts=[{"field": "id", "kind": "TYPE", "expected": "integer", "actual": "string"}],
        prev_entry_hash=None, entry_hash="h1", cassette_s3_key="c1",
    )
    return ProbeEndpointResult("GET /users", "SAFE_READ", ran=True, records=[record])


def inferred_spec():
    return {
        "openapi": "3.1.0",
        "paths": {"/users": {"get": {"summary": "List", "responses": {"200": {"content": {
            "application/json": {"schema": {"type": "object",
                                            "properties": {"id": {"type": "integer"}}}}}}}}}},
    }


def _props(spec):
    op = spec["paths"]["/users"]["get"]
    return op["responses"]["200"]["content"]["application/json"]["schema"]["properties"]


async def test_verify_confirms_and_corrects():
    probe_results = {"GET /users": probe_result_with_type_drift()}
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"refuted": False})  # skeptics can't refute
    result = await Verifier(llm=llm).verify(
        inferred_spec=inferred_spec(), endpoints=[endpoint()],
        probe_results=probe_results, budget=Budget(max_usd=5),
    )

    status = result.endpoint_status["GET /users"]
    assert status["status"] == "VERIFIED"
    assert status["confidence"] >= 0.85
    assert len(result.confirmed_findings) == 1
    assert result.confirmed_findings[0].outcome == "SCHEMA_DRIFT_TYPE"
    assert _props(result.final_spec)["id"] == {"type": "string"}  # spec corrected
    assert result.calibration_samples == [(0.6, 0.0)]  # predicted 0.6, did not match


async def test_findings_rejected_by_skeptics_are_not_applied():
    probe_results = {"GET /users": probe_result_with_type_drift()}
    llm = FakeLLMClient(handler=lambda s, p, sc, t: {"refuted": True})  # skeptics refute
    result = await Verifier(llm=llm).verify(
        inferred_spec=inferred_spec(), endpoints=[endpoint()],
        probe_results=probe_results, budget=Budget(max_usd=5),
    )
    assert result.confirmed_findings == []
    assert _props(result.final_spec)["id"] == {"type": "integer"}  # not corrected
