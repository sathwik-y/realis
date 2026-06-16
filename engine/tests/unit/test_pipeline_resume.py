"""Resume: a checkpointed inference is reused so the pipeline skips infer and continues from
probe, and the orchestrator's checkpoint save/load round-trips through the blob store.
"""

import uuid

import httpx
from fastapi import FastAPI

from vic.adapters.blobstore.base import BlobStore
from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.core.budget import Budget
from vic.crawler.models import CrawledDocument
from vic.emit.emitter import Emitter
from vic.inference.engine import InferenceEngine
from vic.runner.orchestrator import RunOrchestrator
from vic.runner.pipeline import Pipeline
from vic.verify.verifier import Verifier


def _fake_vendor() -> FastAPI:
    app = FastAPI()

    @app.get("/users")
    def list_users():
        return [{"id": "u_1", "email": "a@b.com"}]

    return app


def _llm_handler(system, prompt, schema, tier):
    props = schema.get("properties", {})
    if "endpoints" in props:
        return {"endpoints": [{
            "method": "GET", "path": "/users", "summary": "List users",
            "response_fields": [{"name": "id", "type": "integer"}],
            "evidence_type": "code_sample", "source_quote": "curl .../users",
        }]}
    if "safety_class" in props:
        return {"safety_class": "SAFE_READ"}
    if "refuted" in props:
        return {"refuted": False}
    return {}


def _docs():
    return [CrawledDocument(
        document_id=uuid.uuid4(), url="http://docs/users", content_hash="h",
        s3_key_html="html", s3_key_screenshot="png", crawl_pass=1,
        text="GET /users lists users", links=[],
        code_samples=["curl https://vendor.test/users"],
    )]


class _BoomInference:
    """Stand-in inference that fails if used — proves resume never re-infers."""

    async def infer(self, **kwargs):
        raise AssertionError("inference must be skipped when resuming")


def _pipeline(inference):
    llm = FakeLLMClient(handler=_llm_handler)
    return Pipeline(
        llm=llm, inference=inference, verifier=Verifier(llm=llm), emitter=Emitter()
    )


async def test_resume_skips_inference_and_continues_from_probe():
    llm = FakeLLMClient(handler=_llm_handler)
    captured: dict = {}
    fresh = _pipeline(InferenceEngine(llm=llm, embeddings=FakeEmbeddingClient(dim=64)))
    await fresh.run(
        vendor_name="Acme", base_url="http://vendor.test", documents=_docs(),
        allowed_hosts={"vendor.test"}, transport=httpx.ASGITransport(app=_fake_vendor()),
        budget=Budget(max_usd=20, max_probes=50),
        on_inferred=lambda inf: captured.__setitem__("inf", inf),
    )
    assert "inf" in captured  # fresh run checkpointed its inference

    # resume: inference would raise if called; the run must still probe → verify → emit.
    recheckpointed: list = []
    resumed = _pipeline(_BoomInference())
    result = await resumed.run(
        vendor_name="Acme", base_url="http://vendor.test", documents=[],
        allowed_hosts={"vendor.test"}, transport=httpx.ASGITransport(app=_fake_vendor()),
        budget=Budget(max_usd=20, max_probes=50),
        resume_inferred=captured["inf"],
        on_inferred=lambda inf: recheckpointed.append(inf),
    )
    assert any(e.key == "GET /users" for e in result.inferred.endpoints)
    assert {"PYTHON_SDK", "OPENAPI_SPEC"} <= {a.type for a in result.emission.artifacts}
    assert recheckpointed == []  # resume reuses the checkpoint, doesn't rewrite it


class _MemBlob(BlobStore):
    def __init__(self) -> None:
        self.store: dict[str, bytes] = {}

    def put(self, key, data, content_type="application/octet-stream"):
        self.store[key] = data
        return key

    def get(self, key):
        return self.store[key]

    def exists(self, key):
        return key in self.store

    def delete(self, key):
        self.store.pop(key, None)

    def presign_get(self, key, expires_s=3600):
        return "url"


def test_inference_checkpoint_round_trips():
    orch = RunOrchestrator(session_factory=None, blobstore=_MemBlob(), pipeline=None)
    assert orch._load_inferred("r1") is None  # nothing checkpointed yet
    orch._save_inferred("r1", {"spec": {"a": 1}, "endpoints": ["x"]})
    assert orch._load_inferred("r1") == {"spec": {"a": 1}, "endpoints": ["x"]}
