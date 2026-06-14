from vic.inference.merge import merge_candidates, normalize_path
from vic.inference.models import EndpointCandidate, EvidenceItem, FieldCandidate, ParamCandidate


def _cand(method, path, params=None, resp=None, ev_type="prose"):
    return EndpointCandidate(
        method=method, path=path, summary="s",
        parameters=params or [], request_fields=[], response_fields=resp or [],
        evidence=[EvidenceItem(ev_type, "http://d", "q", 0.5)],
    )


def test_normalize_path():
    assert normalize_path("/Users/{id}/") == "/users/{id}"
    assert normalize_path("/users/:id") == "/users/{id}"
    assert normalize_path("/a?x=1#f") == "/a"
    assert normalize_path("/") == "/"


def test_merge_same_endpoint_with_required_conflict():
    c1 = _cand("GET", "/users", [ParamCandidate("limit", "query", True, "integer")])
    c2 = _cand("get", "/users/", [ParamCandidate("limit", "query", False, "integer")])
    merged = merge_candidates([c1, c2])
    assert len(merged) == 1
    ep = merged[0]
    assert ep.key == "GET /users"
    assert len(ep.evidence) == 2
    assert any(c.field == "param:limit.required" for c in ep.conflicts)
    assert ep.parameters[0].required is False  # uncertain → optional


def test_response_type_conflict_recorded():
    c1 = _cand("GET", "/x", resp=[FieldCandidate("id", "integer")])
    c2 = _cand("GET", "/x", resp=[FieldCandidate("id", "string")])
    ep = merge_candidates([c1, c2])[0]
    assert any(c.field == "response:id.type" for c in ep.conflicts)


def test_distinct_endpoints_not_merged():
    merged = merge_candidates([_cand("GET", "/a"), _cand("POST", "/a"), _cand("GET", "/b")])
    assert {e.key for e in merged} == {"GET /a", "POST /a", "GET /b"}
