from vic.diffing.semantic_diff import semantic_diff


def op(props=None, params=None):
    return {"get": {"summary": "", "parameters": params or [], "responses": {"200": {"content": {
        "application/json": {"schema": {"type": "object", "properties": props or {}}}}}}}}


def spec(paths):
    return {"openapi": "3.1.0", "paths": paths}


def _only(changes, kind):
    return next(c for c in changes if c.kind == kind)


def test_added_and_removed_endpoint():
    changes = semantic_diff(spec({"/a": op()}), spec({"/b": op()}))
    kinds = {(c.kind, c.endpoint_key) for c in changes}
    assert ("ADDED_ENDPOINT", "GET /b") in kinds
    assert ("REMOVED_ENDPOINT", "GET /a") in kinds
    assert _only(changes, "REMOVED_ENDPOINT").breaking


def test_added_required_param_is_breaking():
    curr = spec({"/a": op(params=[{"name": "q", "in": "query", "required": True,
                                    "schema": {"type": "string"}}])})
    c = _only(semantic_diff(spec({"/a": op()}), curr), "ADDED_REQUIRED_PARAM")
    assert c.breaking and c.semver_impact == "MAJOR"


def test_added_optional_param_is_minor():
    curr = spec({"/a": op(params=[{"name": "q", "in": "query", "required": False,
                                   "schema": {"type": "string"}}])})
    c = _only(semantic_diff(spec({"/a": op()}), curr), "ADDED_OPTIONAL_PARAM")
    assert not c.breaking and c.semver_impact == "MINOR"


def test_response_field_removed_is_breaking():
    prev = spec({"/a": op(props={"id": {"type": "string"}, "name": {"type": "string"}})})
    curr = spec({"/a": op(props={"id": {"type": "string"}})})
    assert _only(semantic_diff(prev, curr), "RESPONSE_FIELD_REMOVED").breaking


def test_response_field_added_is_minor():
    prev = spec({"/a": op(props={"id": {"type": "string"}})})
    curr = spec({"/a": op(props={"id": {"type": "string"}, "extra": {"type": "boolean"}})})
    c = _only(semantic_diff(prev, curr), "RESPONSE_FIELD_ADDED")
    assert not c.breaking and c.semver_impact == "MINOR"


def test_type_change_is_breaking():
    prev = spec({"/a": op(props={"id": {"type": "integer"}})})
    curr = spec({"/a": op(props={"id": {"type": "string"}})})
    c = _only(semantic_diff(prev, curr), "RESPONSE_FIELD_TYPE_CHANGED")
    assert c.breaking and "integer" in c.detail


def test_became_nullable_is_breaking():
    prev = spec({"/a": op(props={"id": {"type": "string"}})})
    curr = spec({"/a": op(props={"id": {"type": ["string", "null"]}})})
    assert _only(semantic_diff(prev, curr), "RESPONSE_FIELD_NULLABLE").breaking


def test_identical_specs_no_change():
    a = spec({"/a": op(props={"id": {"type": "string"}})})
    b = spec({"/a": op(props={"id": {"type": "string"}})})
    assert semantic_diff(a, b) == []
