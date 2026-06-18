"""End-to-end inference over fixture documents with a scripted fake LLM. Proves the pipeline
merges across pages, records conflicts, grades confidence, and emits a valid OpenAPI 3.1 spec.
"""

import uuid

from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.crawler.models import CrawledDocument
from vic.inference.engine import InferenceEngine


def _doc(url, text, code=None):
    return CrawledDocument(
        uuid.uuid4(), url, "h", f"html/{url}", f"png/{url}", 1, text, [], code or []
    )


def _handler(system, prompt, schema, tier):
    if "page1" in prompt:
        return {"endpoints": [{
            "method": "GET", "path": "/users", "summary": "List users",
            "parameters": [
                {"name": "limit", "location": "query", "required": True, "type": "integer"}
            ],
            "response_fields": [
                {"name": "id", "type": "string"}, {"name": "email", "type": "string"}
            ],
            "evidence_type": "code_sample", "source_quote": "curl .../users",
        }]}
    if "page2" in prompt:
        return {"endpoints": [{
            "method": "POST", "path": "/users", "summary": "Create user",
            "request_fields": [{"name": "email", "type": "string", "required": True}],
            "response_fields": [{"name": "id", "type": "string"}],
            "evidence_type": "code_sample", "source_quote": "curl -X POST .../users",
        }]}
    if "page3" in prompt:  # conflicting claim: limit optional
        return {"endpoints": [{
            "method": "GET", "path": "/users", "summary": "List",
            "parameters": [
                {"name": "limit", "location": "query", "required": False, "type": "integer"}
            ],
            "evidence_type": "prose", "source_quote": "limit is optional",
        }]}
    return {"endpoints": []}


async def test_infer_produces_spec_with_evidence_and_conflicts():
    docs = [
        _doc("http://d/page1", "GET /users", code=[
            "curl https://api.example.com/users -H 'Authorization: Bearer x'"]),
        _doc("http://d/page2", "POST /users", code=["curl -X POST https://api.example.com/users"]),
        _doc("http://d/page3", "limit optional"),
    ]
    engine = InferenceEngine(
        llm=FakeLLMClient(handler=_handler), embeddings=FakeEmbeddingClient(dim=64)
    )
    budget = Budget(max_usd=10)
    result = await engine.infer(vendor_name="Acme", documents=docs, budget=budget)

    assert result.spec["openapi"] == "3.1.0"
    assert "get" in result.spec["paths"]["/users"]
    assert "post" in result.spec["paths"]["/users"]

    assert {e.key for e in result.endpoints} == {"GET /users", "POST /users"}
    get_users = next(e for e in result.endpoints if e.key == "GET /users")
    assert len(get_users.evidence) == 2  # merged from page1 + page3
    assert any(c.field == "param:limit.required" for c in get_users.conflicts)

    assert all(e.confidence > 0 for e in result.endpoints)
    assert result.detection.base_url == "https://api.example.com"
    assert result.detection.auth_type == "BEARER"
    assert budget.spent_usd > 0  # charged for the LLM calls


async def test_infer_normalizes_host_mistaken_for_path():
    # The LLM emits the API domain as the path ('/agify.io'); detection finds the real host.
    # The pipeline must collapse it to root so the probe hits the API instead of a 404.
    def handler(system, prompt, schema, tier):
        return {"endpoints": [{
            "method": "GET", "path": "/agify.io", "summary": "Estimate age",
            "parameters": [
                {"name": "name", "location": "query", "required": True, "type": "string"}
            ],
            "response_fields": [{"name": "age", "type": "integer", "nullable": True}],
            "evidence_type": "code_sample", "source_quote": "curl https://api.agify.io?name=bob",
        }]}

    docs = [_doc("http://d/p", "Agify", code=["curl 'https://api.agify.io?name=bob'"])]
    engine = InferenceEngine(
        llm=FakeLLMClient(handler=handler), embeddings=FakeEmbeddingClient(dim=64)
    )
    result = await engine.infer(vendor_name="Agify", documents=docs, budget=Budget(max_usd=10))

    assert [e.path for e in result.endpoints] == ["/"]
    assert "/" in result.spec["paths"]


async def test_infer_prefers_code_sample_url_path_and_merges():
    # The LLM guesses '/api' from the cURL's subdomain, but the URL's real path is '/'. The
    # code-sample endpoint and a prose '/' endpoint must collapse to a single GET /.
    def handler(system, prompt, schema, tier):
        return {"endpoints": [
            {"method": "GET", "path": "/api",
             "parameters": [
                 {"name": "name", "location": "query", "required": True, "type": "string"},
                 {"name": "apikey", "location": "query", "required": False, "type": "string"},
             ],
             "evidence_type": "code_sample",
             "source_quote": 'curl "https://api.agify.io?name=michael&apikey=YOUR_API_KEY"'},
            {"method": "GET", "path": "/",
             "parameters": [
                 {"name": "name", "location": "query", "required": True, "type": "string"},
             ],
             "evidence_type": "prose", "source_quote": "pass a name to our API"},
        ]}

    docs = [_doc("http://d/p", "Agify", code=["curl 'https://api.agify.io?name=bob'"])]
    engine = InferenceEngine(
        llm=FakeLLMClient(handler=handler), embeddings=FakeEmbeddingClient(dim=64)
    )
    result = await engine.infer(vendor_name="Agify", documents=docs, budget=Budget(max_usd=10))

    assert [e.path for e in result.endpoints] == ["/"]
    assert list(result.spec["paths"].keys()) == ["/"]


async def test_infer_drops_prose_only_endpoints():
    # A real endpoint (code sample) survives; prose-only "endpoints" the LLM hallucinated from
    # marketing/login pages (e.g. POST /login, POST /spreadsheets) are dropped.
    def handler(system, prompt, schema, tier):
        return {"endpoints": [
            {"method": "GET", "path": "/", "summary": "Estimate age",
             "parameters": [{"name": "name", "location": "query", "required": True, "type": "string"}],
             "evidence_type": "code_sample", "source_quote": "curl https://api.agify.io?name=bob"},
            {"method": "POST", "path": "/login", "summary": "Sign in",
             "evidence_type": "prose", "source_quote": "Sign in to your account"},
            {"method": "POST", "path": "/spreadsheets", "summary": "Sheets",
             "evidence_type": "prose", "source_quote": "Use our spreadsheets add-on"},
        ]}

    docs = [_doc("http://d/p", "Agify", code=["curl 'https://api.agify.io?name=bob'"])]
    engine = InferenceEngine(
        llm=FakeLLMClient(handler=handler), embeddings=FakeEmbeddingClient(dim=64)
    )
    result = await engine.infer(vendor_name="Agify", documents=docs, budget=Budget(max_usd=10))

    assert [(e.method, e.path) for e in result.endpoints] == [("GET", "/")]
    assert list(result.spec["paths"].keys()) == ["/"]
