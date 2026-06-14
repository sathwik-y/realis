from types import SimpleNamespace

from vic.inference.models import FieldCandidate
from vic.probe.cassette import Cassette, build_cassette, sanitize_headers, verify_offline
from vic.probe.observe import observe


def ep(*fields):
    return SimpleNamespace(response_fields=list(fields))


def test_sanitize_strips_secrets():
    s = sanitize_headers({"Authorization": "Bearer x", "X-API-Key": "k", "Accept": "json"})
    assert s["Authorization"] == "<redacted>"
    assert s["X-API-Key"] == "<redacted>"
    assert s["Accept"] == "json"


def test_build_redacts_and_verifies_offline():
    e = ep(FieldCandidate("id", "integer"))
    obs = observe(e, 200, {"id": "u_1"})
    req = {"method": "GET", "url": "http://v/users?x=1",
           "headers": {"Authorization": "Bearer secret"}, "body": None}
    cas = build_cassette(e, req, 200, {"id": "u_1"}, obs)
    assert cas.request_headers["Authorization"] == "<redacted>"
    assert cas.url == "http://v/users"  # query stripped
    assert cas.assertion["outcome"] == "SCHEMA_DRIFT_TYPE"
    assert verify_offline(cas)  # re-derives the outcome with no creds, no network


def test_json_roundtrip():
    e = ep(FieldCandidate("id", "integer"))
    obs = observe(e, 200, {"id": "x"})
    cas = build_cassette(e, {"method": "GET", "url": "http://v/u", "headers": {}, "body": None},
                         200, {"id": "x"}, obs)
    assert verify_offline(Cassette.from_json(cas.to_json()))


def test_verify_fails_if_response_changed():
    e = ep(FieldCandidate("id", "integer"))
    obs = observe(e, 200, {"id": "x"})  # type drift recorded
    cas = build_cassette(e, {"method": "GET", "url": "http://v/u", "headers": {}, "body": None},
                         200, {"id": "x"}, obs)
    cas.response_body = {"id": 1}  # now actually matches → re-derived MATCH != recorded drift
    assert not verify_offline(cas)
