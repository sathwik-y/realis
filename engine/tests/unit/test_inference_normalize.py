import pytest

from vic.inference.models import (
    DetectionResult,
    EvidenceItem,
    FieldCandidate,
    InferredEndpoint,
    ParamCandidate,
)
from vic.inference.normalize import (
    build_openapi,
    normalize_endpoint_path,
    path_from_code_sample,
)


def _code(quote: str) -> list[EvidenceItem]:
    return [EvidenceItem("code_sample", "http://d", quote, 0.9)]


def test_path_from_code_sample_uses_the_request_url_path():
    host = "api.agify.io"
    # The cURL URL has no path (just host + query); the path is '/', NOT the '/api' an LLM guesses
    # from the subdomain.
    assert path_from_code_sample(_code('curl "https://api.agify.io?name=x&apikey=Y"'), host) == "/"
    assert (
        path_from_code_sample(_code("curl https://api.agify.io/v1/people -H a"), host)
        == "/v1/people"
    )


def test_path_from_code_sample_ignores_prose_unrelated_hosts_and_missing_host():
    host = "api.agify.io"
    assert path_from_code_sample([EvidenceItem("prose", "u", "GET the api", 0.5)], host) is None
    assert path_from_code_sample(_code("curl https://other.example.com/x"), host) is None
    assert path_from_code_sample(_code("curl https://api.agify.io/x"), None) is None
    assert path_from_code_sample(_code("no url in here"), host) is None


@pytest.mark.parametrize(
    ("path", "host", "expected"),
    [
        # The LLM sometimes emits the API host as the path; the host belongs in `servers`,
        # so a domain-shaped first segment that matches the detected host collapses to root.
        ("/agify.io", "api.agify.io", "/"),
        ("agify.io", "api.agify.io", "/"),
        ("/api.agify.io", "api.agify.io", "/"),
        # Genuine paths are left alone (even when a segment has a dot but isn't the host).
        ("/users", "api.example.com", "/users"),
        ("/v1/people", "api.example.com", "/v1/people"),
        ("/v2.0/users", "api.example.com", "/v2.0/users"),
        # Always normalises to a leading slash, host or not.
        ("people", None, "/people"),
        ("/v1/people", None, "/v1/people"),
    ],
)
def test_normalize_endpoint_path(path, host, expected):
    assert normalize_endpoint_path(path, host) == expected


def test_build_openapi_structure():
    ep = InferredEndpoint(
        "GET", "/users", "List",
        [ParamCandidate("limit", "query", False, "integer")],
        [], [FieldCandidate("id", "string", nullable=True)], [], confidence=0.9,
    )
    detection = DetectionResult(
        base_url="https://api.x", sandbox_url=None, auth_type="BEARER", rate_limits=[]
    )
    spec = build_openapi("Acme", [ep], detection)

    assert spec["openapi"] == "3.1.0"
    assert spec["servers"] == [{"url": "https://api.x"}]
    op = spec["paths"]["/users"]["get"]
    assert op["x-veritas"]["confidence"] == 0.9
    assert op["x-veritas"]["status"] == "DOCS_ONLY"
    assert op["parameters"][0]["in"] == "query"
    schema = op["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema["properties"]["id"]["type"] == ["string", "null"]  # OpenAPI 3.1 nullability
    assert spec["x-veritas-detection"]["auth_type"] == "BEARER"
