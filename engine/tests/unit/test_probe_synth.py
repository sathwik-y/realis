from types import SimpleNamespace

from vic.inference.models import FieldCandidate, ParamCandidate
from vic.probe.synth import synth_param_sets


def ep(path, params=None, fields=None):
    return SimpleNamespace(path=path, parameters=params or [], request_fields=fields or [])


def test_path_param_uses_harvested_id():
    sets = synth_param_sets(ep("/users/{uid}"), harvested={"uid": ["real_1", "real_2"]})
    assert sets[0].path_params["uid"] == "real_1"


def test_path_param_falls_back_to_uuid():
    sets = synth_param_sets(ep("/users/{uid}"))
    assert sets[0].path_params["uid"]  # a generated uuid


def test_required_query_param_filled():
    sets = synth_param_sets(ep("/x", params=[ParamCandidate("limit", "query", True, "integer")]))
    assert sets[0].query["limit"] == 1


def test_required_body_field_filled():
    sets = synth_param_sets(ep("/x", fields=[FieldCandidate("email", "string", required=True)]))
    assert sets[0].body == {"email": "example"}


def test_synth_omits_fabricated_credentials():
    # We can't invent a real API key; a fabricated one just yields 401. Probe without it so the
    # happy path tests the unauthenticated behaviour the docs describe.
    params = [
        ParamCandidate("name", "query", True, "string"),
        ParamCandidate("apikey", "query", True, "string"),
        ParamCandidate("access_token", "query", True, "string"),
    ]
    happy = synth_param_sets(ep("/", params=params))[0]
    assert "name" in happy.query
    assert "apikey" not in happy.query
    assert "access_token" not in happy.query


def test_edge_sets_for_string_query():
    sets = synth_param_sets(ep("/x", params=[ParamCandidate("q", "query", True, "string")]))
    labels = {s.label for s in sets}
    assert {"happy", "edge:empty", "edge:unicode"} <= labels
    empty = next(s for s in sets if s.label == "edge:empty")
    assert empty.query["q"] == ""
