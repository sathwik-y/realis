from vic.inference.models import DetectionResult, FieldCandidate, InferredEndpoint, ParamCandidate
from vic.inference.normalize import build_openapi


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
