"""End-to-end: fixture docs → infer → probe (fake vendor) → verify → emit. Proves the whole
spine works — docs say `id` is an integer, the live API returns a string, the finding is
confirmed, the spec is corrected, and all artifacts are produced. No network, no real LLM.
"""

import uuid

import httpx
from fastapi import FastAPI

from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.crawler.models import CrawledDocument
from vic.emit.emitter import Emitter
from vic.inference.engine import InferenceEngine
from vic.runner.pipeline import Pipeline
from vic.verify.verifier import Verifier


def _fake_vendor() -> FastAPI:
    app = FastAPI()

    @app.get("/users")
    def list_users():  # docs say id is integer; vendor returns string
        return [{"id": "u_1", "email": "a@b.com"}, {"id": "u_2", "email": "c@d.com"}]

    return app


def _llm_handler(system, prompt, schema, tier):
    props = schema.get("properties", {})
    if "endpoints" in props:  # segmentation
        return {"endpoints": [{
            "method": "GET", "path": "/users", "summary": "List users",
            "response_fields": [{"name": "id", "type": "integer"},
                                {"name": "email", "type": "string"}],
            "evidence_type": "code_sample", "source_quote": "curl .../users",
        }]}
    if "safety_class" in props:
        return {"safety_class": "SAFE_READ"}
    if "refuted" in props:  # adversarial skeptics cannot refute → finding confirmed
        return {"refuted": False}
    return {}


def _docs():
    return [CrawledDocument(
        document_id=uuid.uuid4(), url="http://docs/users", content_hash="h",
        s3_key_html="html", s3_key_screenshot="png", crawl_pass=1,
        text="GET /users lists users", links=[],
        code_samples=["curl https://vendor.test/users"],
    )]


async def test_full_pipeline_finds_and_corrects_drift():
    llm = FakeLLMClient(handler=_llm_handler)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=FakeEmbeddingClient(dim=64)),
        verifier=Verifier(llm=llm),
        emitter=Emitter(),
    )
    result = await pipeline.run(
        vendor_name="Acme", base_url="http://vendor.test", documents=_docs(),
        allowed_hosts={"vendor.test"}, transport=httpx.ASGITransport(app=_fake_vendor()),
        budget=Budget(max_usd=20, max_probes=50),
    )

    # inference found the endpoint
    assert any(e.key == "GET /users" for e in result.inferred.endpoints)
    # probe observed the type drift
    assert result.probe_results["GET /users"].records[0].outcome == "SCHEMA_DRIFT_TYPE"
    # verification confirmed the finding and corrected the spec
    confirmed = result.verification.confirmed_findings
    assert any(f.outcome == "SCHEMA_DRIFT_TYPE" for f in confirmed)
    props = (result.verification.final_spec["paths"]["/users"]["get"]["responses"]["200"]
             ["content"]["application/json"]["schema"]["properties"])
    assert props["id"] == {"type": "string"}  # corrected to observed truth
    # emitter produced the full artifact set
    types = {a.type for a in result.emission.artifacts}
    assert {"PYTHON_SDK", "MCP_SERVER", "TEST_SUITE", "FINDINGS_MD", "OPENAPI_SPEC"} <= types
