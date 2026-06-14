from vic.verify.finalize import finalize_spec
from vic.verify.models import Finding


def spec_with_users():
    return {
        "openapi": "3.1.0",
        "paths": {"/users": {"get": {"summary": "List", "responses": {"200": {"content": {
            "application/json": {"schema": {"type": "object",
                                            "properties": {"id": {"type": "integer"}}}}}}}}}},
    }


def type_finding(confirmed):
    return Finding(
        "GET /users", "MAJOR", "SCHEMA_DRIFT_TYPE", "c", "o", "fix", "e",
        {"field": "id", "kind": "TYPE", "expected": "integer", "actual": "string"},
        ["h"], [], confirmed=confirmed,
    )


def _props(spec):
    op = spec["paths"]["/users"]["get"]
    return op["responses"]["200"]["content"]["application/json"]["schema"]["properties"]


def test_status_and_confidence_applied():
    status = {"GET /users": {"status": "VERIFIED", "confidence": 0.93}}
    spec = finalize_spec(spec_with_users(), status, [])
    xv = spec["paths"]["/users"]["get"]["x-veritas"]
    assert xv["status"] == "VERIFIED"
    assert xv["confidence"] == 0.93


def test_confirmed_type_correction_applied():
    spec = finalize_spec(
        spec_with_users(),
        {"GET /users": {"status": "VERIFIED", "confidence": 0.9}},
        [type_finding(confirmed=True)],
    )
    assert _props(spec)["id"] == {"type": "string"}  # corrected to observed truth
    assert spec["x-veritas-findings"][0]["outcome"] == "SCHEMA_DRIFT_TYPE"


def test_unconfirmed_finding_not_applied():
    spec = finalize_spec(
        spec_with_users(),
        {"GET /users": {"status": "VERIFIED", "confidence": 0.9}},
        [type_finding(confirmed=False)],
    )
    assert _props(spec)["id"] == {"type": "integer"}  # unchanged
    assert spec["x-veritas-findings"] == []
