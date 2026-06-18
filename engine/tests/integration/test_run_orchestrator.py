"""Drives RunOrchestrator end-to-end against a real Postgres (Testcontainers) + MinIO blob.

Seeds a vendor + run, then runs the orchestrator with a FakeLLM, a monkeypatched crawl that
returns fixture docs, and a local fake vendor whose ``GET /users`` returns ``id`` as a string
while the docs say integer. Asserts the run reaches COMPLETED with a confirmed finding plus the
endpoint, probe, documents, and artifacts all persisted to Postgres + blob.
"""

import http.server
import json
import socketserver
import threading
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import vic.db.models as m
from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.crawler.models import CrawledDocument, CrawlResult
from vic.emit.emitter import Emitter
from vic.inference.engine import InferenceEngine
from vic.runner.orchestrator import RunOrchestrator
from vic.runner.pipeline import Pipeline
from vic.verify.verifier import Verifier


class _DriftHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # docs say id is integer; this vendor returns it as a string
        body = json.dumps([{"id": "u_1", "email": "a@b.com"}, {"id": "u_2", "email": "c@d.com"}])
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):  # silence
        pass


@pytest.fixture
def fake_vendor():
    server = socketserver.TCPServer(("127.0.0.1", 0), _DriftHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()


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
    if "refuted" in props:  # skeptics cannot refute → finding confirmed
        return {"refuted": False}
    return {}


def _docs():
    return [CrawledDocument(
        document_id=uuid.uuid4(), url="http://docs/users", content_hash="h",
        s3_key_html="html", s3_key_screenshot="png", crawl_pass=1,
        text="GET /users lists users", links=[], code_samples=["curl http://vendor/users"],
    )]


async def test_orchestrator_persists_completed_run(pg_url, fake_vendor, blobstore, monkeypatch):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    user_id, vendor_id, run_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    async with sf() as s:
        s.add(m.User(id=user_id, email="o@example.com", password_hash="x"))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://docs",
                       sandbox_base_url=fake_vendor, auth_type="UNKNOWN"))
        await s.commit()
        s.add(m.Run(id=run_id, vendor_id=vendor_id, status="PENDING_CONFIRM",
                    max_usd=20, max_probes=50))
        await s.commit()

    llm = FakeLLMClient(handler=_llm_handler)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=FakeEmbeddingClient(dim=64)),
        verifier=Verifier(llm=llm),
        emitter=Emitter(),
        blobstore=blobstore,
    )
    orch = RunOrchestrator(session_factory=sf, blobstore=blobstore, pipeline=pipeline)

    async def fake_crawl(vendor, rid):
        return CrawlResult(documents=_docs(), pages_fetched=1)

    monkeypatch.setattr(orch, "_crawl", fake_crawl)

    await orch.execute(run_id)

    async with sf() as s:
        run = await s.get(m.Run, run_id)
        assert run.status == "COMPLETED"
        assert run.completed_at is not None
        assert run.cost_actual_usd is not None

        docs = (await s.execute(
            select(m.Document).where(m.Document.run_id == run_id))).scalars().all()
        assert len(docs) == 1

        endpoints = (await s.execute(
            select(m.Endpoint).where(m.Endpoint.vendor_id == vendor_id))).scalars().all()
        assert any(e.method == "GET" and e.path == "/users" for e in endpoints)

        probes = (await s.execute(
            select(m.ProbeResult).where(m.ProbeResult.run_id == run_id))).scalars().all()
        assert len(probes) >= 1

        findings = (await s.execute(
            select(m.Finding).where(m.Finding.run_id == run_id))).scalars().all()
        assert any(f.confirmed and "integer" in (f.claim_in_docs or "") for f in findings)

        artifacts = (await s.execute(
            select(m.GeneratedArtifact).where(
                m.GeneratedArtifact.run_id == run_id))).scalars().all()
        types = {a.artifact_type for a in artifacts}
        assert {"PYTHON_SDK", "MCP_SERVER", "OPENAPI_SPEC", "ZIP_BUNDLE"} <= types
        # Every artifact's s3_key must be a real, downloadable object (not a bare prefix),
        # otherwise the presigned download 404s.
        for a in artifacts:
            assert a.s3_key.endswith(".zip"), a.s3_key
            assert blobstore.exists(a.s3_key), a.s3_key

    assert blobstore.exists(f"artifacts/{run_id}/bundle.zip")
    await engine.dispose()


async def test_orchestrator_rerun_upserts_endpoints(pg_url, fake_vendor, blobstore, monkeypatch):
    # Endpoints are per-vendor entities keyed on vendor|method|path; a second run that re-infers the
    # same endpoint must UPDATE it, not insert a duplicate (which violates the unique key and aborts
    # the run). Re-running a vendor is the normal case, so this must just work.
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    user_id, vendor_id = uuid.uuid4(), uuid.uuid4()
    async with sf() as s:
        s.add(m.User(id=user_id, email="rerun@example.com", password_hash="x"))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://docs",
                       sandbox_base_url=fake_vendor, auth_type="UNKNOWN"))
        await s.commit()

    llm = FakeLLMClient(handler=_llm_handler)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=FakeEmbeddingClient(dim=64)),
        verifier=Verifier(llm=llm), emitter=Emitter(), blobstore=blobstore,
    )
    orch = RunOrchestrator(session_factory=sf, blobstore=blobstore, pipeline=pipeline)

    async def fake_crawl(vendor, rid):
        return CrawlResult(documents=_docs(), pages_fetched=1)

    monkeypatch.setattr(orch, "_crawl", fake_crawl)

    run_ids = []
    for _ in range(2):
        rid = uuid.uuid4()
        async with sf() as s:
            s.add(m.Run(id=rid, vendor_id=vendor_id, status="PENDING_CONFIRM",
                        max_usd=20, max_probes=50))
            await s.commit()
        await orch.execute(rid)
        run_ids.append(rid)

    async with sf() as s:
        for rid in run_ids:
            assert (await s.get(m.Run, rid)).status == "COMPLETED"
        users = (await s.execute(select(m.Endpoint).where(
            m.Endpoint.vendor_id == vendor_id, m.Endpoint.path == "/users"))).scalars().all()
        assert len(users) == 1  # upserted across runs, not duplicated
    await engine.dispose()
