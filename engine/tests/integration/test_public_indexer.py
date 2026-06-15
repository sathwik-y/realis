"""PublicIndexer end-to-end against Postgres + MinIO: a private finding (with a probe cassette)
is redacted, screened, embedded, attested, and inserted as a public_findings row; the published
attestation bundle verifies offline. Denied screening and already-promoted findings are no-ops.
"""

import io
import uuid
import zipfile

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import vic.db.models as m
from vic.adapters.embeddings.fake import FakeEmbeddingClient
from vic.adapters.llm.fake import FakeLLMClient
from vic.emit.attestation import verify_attestation_files
from vic.probe.cassette import Cassette
from vic.public.indexer import PublicIndexer

_ALLOW = FakeLLMClient(handler=lambda s, p, sc, t: {"allow": True, "reason": "factual"})
_DENY = FakeLLMClient(handler=lambda s, p, sc, t: {"allow": False, "reason": "defamatory"})


def _cassette_json() -> str:
    # docs say id is an integer; the recorded response returns it as a string → SCHEMA_DRIFT_TYPE,
    # which verify_offline re-derives from the cassette with no network.
    return Cassette(
        method="GET", url="http://vendor/users", request_headers={}, request_body=None,
        response_status=200, response_body={"id": "u_1", "email": "a@b.com"},
        expected_fields=[{"name": "id", "type": "integer", "nullable": False}],
        assertion={"outcome": "SCHEMA_DRIFT_TYPE", "drifts": []},
    ).to_json()


async def _seed_finding(sf, blobstore, *, claim: str) -> uuid.UUID:
    user_id, vendor_id, run_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    cassette_key = f"cassettes/{run_id}/{uuid.uuid4()}.json"
    blobstore.put(cassette_key, _cassette_json().encode("utf-8"), "application/json")

    async with sf() as s:
        s.add(m.User(id=user_id, email=f"{user_id}@e.com", password_hash="x"))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://docs"))
        await s.commit()
        s.add(m.Run(id=run_id, vendor_id=vendor_id, status="COMPLETED"))
        endpoint = m.Endpoint(vendor_id=vendor_id, method="GET", path="/users",
                              unique_key=f"{vendor_id}|GET|/users")
        s.add(endpoint)
        await s.flush()
        probe = m.ProbeResult(run_id=run_id, endpoint_id=endpoint.id, request={}, entry_hash="h",
                              outcome="SCHEMA_DRIFT_TYPE", cassette_s3_key=cassette_key)
        s.add(probe)
        await s.flush()
        finding = m.Finding(
            run_id=run_id, endpoint_id=endpoint.id, severity="MAJOR", claim_in_docs=claim,
            observed_reality="id is returned as a string", suggested_correction="Mark id as string",
            confirmed=True, observed_reality_probe_ids=[probe.id],
        )
        s.add(finding)
        await s.commit()
        return finding.id


async def test_publish_redacts_embeds_and_attests(pg_url, blobstore):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    finding_id = await _seed_finding(
        sf, blobstore, claim="id is an integer; auth uses sk_live_ABCDEFGH12345678")

    indexer = PublicIndexer(session_factory=sf, blobstore=blobstore,
                            embeddings=FakeEmbeddingClient(dim=1536), llm=_ALLOW)
    public_id = await indexer.publish(finding_id)
    assert public_id is not None

    async with sf() as s:
        pf = await s.get(m.PublicFinding, public_id)
        assert pf.vendor_name == "Acme"
        assert pf.endpoint_method == "GET" and pf.endpoint_path == "/users"
        assert "sk_live_ABCDEFGH12345678" not in pf.redacted_claim_docs
        assert "<redacted-key>" in pf.redacted_claim_docs
        assert len(pf.embedding) == 1536
        assert pf.attestation_signature and pf.attestation_pubkey and pf.attestation_s3_key

        finding = await s.get(m.Finding, finding_id)
        assert finding.public_finding_id == public_id
        assert finding.user_status == "PROMOTED_PUBLIC"

    # the published bundle verifies offline (signature + cassette hash + re-derived outcome)
    zip_bytes = blobstore.get(pf.attestation_s3_key)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        files = {name: zf.read(name) for name in zf.namelist()}
    assert verify_attestation_files(files) is True

    await engine.dispose()


async def test_publish_is_idempotent(pg_url, blobstore):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    finding_id = await _seed_finding(sf, blobstore, claim="id is an integer")

    indexer = PublicIndexer(session_factory=sf, blobstore=blobstore,
                            embeddings=FakeEmbeddingClient(dim=1536), llm=_ALLOW)
    first = await indexer.publish(finding_id)
    second = await indexer.publish(finding_id)
    assert first == second

    async with sf() as s:
        count = await s.scalar(
            select(func.count()).select_from(m.PublicFinding)
            .where(m.PublicFinding.source_finding_id == finding_id))
        assert count == 1
    await engine.dispose()


async def test_publish_denied_by_moderation_is_noop(pg_url, blobstore):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    finding_id = await _seed_finding(sf, blobstore, claim="VendorCorp is lying and fraudulent")

    indexer = PublicIndexer(session_factory=sf, blobstore=blobstore,
                            embeddings=FakeEmbeddingClient(dim=1536), llm=_DENY)
    assert await indexer.publish(finding_id) is None

    async with sf() as s:
        finding = await s.get(m.Finding, finding_id)
        assert finding.public_finding_id is None
        count = await s.scalar(
            select(func.count()).select_from(m.PublicFinding)
            .where(m.PublicFinding.source_finding_id == finding_id))
        assert count == 0
    await engine.dispose()
