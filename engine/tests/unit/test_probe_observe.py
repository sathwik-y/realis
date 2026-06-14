from types import SimpleNamespace

from vic.inference.models import FieldCandidate
from vic.probe.observe import json_type, observe


def ep(*fields):
    return SimpleNamespace(response_fields=list(fields))


def F(name, type_, nullable=False):
    return FieldCandidate(name, type_, nullable=nullable)


def test_match():
    o = observe(ep(F("id", "integer"), F("email", "string")), 200, {"id": 1, "email": "a@b"})
    assert o.outcome == "MATCH"


def test_type_drift_records_field():
    o = observe(ep(F("id", "integer")), 200, {"id": "u_1"})
    assert o.outcome == "SCHEMA_DRIFT_TYPE"
    assert o.drifts[0].field == "id"
    assert o.drifts[0].expected == "integer"
    assert o.drifts[0].actual == "string"


def test_missing_field():
    o = observe(ep(F("id", "integer"), F("name", "string")), 200, {"id": 1})
    assert o.outcome == "SCHEMA_DRIFT_MISSING_FIELD"


def test_nullable_drift():
    o = observe(ep(F("created", "string")), 200, {"created": None})
    assert o.outcome == "SCHEMA_DRIFT_NULLABLE"


def test_nullable_ok_when_declared():
    o = observe(ep(F("created", "string", nullable=True)), 200, {"created": None})
    assert o.outcome == "MATCH"


def test_extra_field():
    o = observe(ep(F("id", "integer")), 200, {"id": 1, "surprise": True})
    assert o.outcome == "SCHEMA_DRIFT_EXTRA_FIELD"


def test_integer_ok_for_number():
    assert observe(ep(F("amount", "number")), 200, {"amount": 5}).outcome == "MATCH"


def test_list_body_uses_first_item():
    o = observe(ep(F("id", "integer")), 200, [{"id": "x"}, {"id": "y"}])
    assert o.outcome == "SCHEMA_DRIFT_TYPE"


def test_status_code_outcomes():
    e = ep(F("id", "integer"))
    assert observe(e, 404, {}).outcome == "ENDPOINT_404"
    assert observe(e, 401, {}).outcome == "AUTH_REQUIRED_BUT_UNDOCUMENTED"
    assert observe(e, 429, {}).outcome == "RATE_LIMITED"
    assert observe(e, 400, {"err": "x"}).outcome == "PARAM_REQUIRED_BUT_UNDOCUMENTED"
    assert observe(e, 500, {}).outcome == "ERROR_SHAPE"
    assert observe(e, 200, {"id": 1}, error="boom").outcome == "REQUEST_ERROR"


def test_json_type():
    assert json_type(True) == "boolean"  # bool before int
    assert json_type(1) == "integer"
    assert json_type(1.5) == "number"
    assert json_type("x") == "string"
    assert json_type([]) == "array"
    assert json_type({}) == "object"
    assert json_type(None) == "null"
