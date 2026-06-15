"""Real end-to-end run against a live API. Seeds a vendor + run, drives the RunOrchestrator
(real crawl + real Gemini + real probe), and prints a summary.

Run from the repo root so .env loads:
  engine/.venv/Scripts/python engine/scripts/real_run.py [name] [docs_url] [base_url]

Defaults to jsonplaceholder; pass a quirkier API to surface a real docs-vs-reality finding.
"""

import asyncio
import sys

sys.path.insert(0, "engine/src")

from vic.adapters.blobstore import get_blobstore  # noqa: E402
from vic.adapters.embeddings.fake import FakeEmbeddingClient  # noqa: E402
from vic.adapters.llm import get_llm  # noqa: E402
from vic.config import get_settings  # noqa: E402
from vic.db import models as m  # noqa: E402
from vic.db.base import get_sessionmaker  # noqa: E402
from vic.emit.emitter import Emitter  # noqa: E402
from vic.inference.engine import InferenceEngine  # noqa: E402
from vic.runner.orchestrator import RunOrchestrator  # noqa: E402
from vic.runner.pipeline import Pipeline  # noqa: E402
from vic.verify.verifier import Verifier  # noqa: E402

NAME = sys.argv[1] if len(sys.argv) > 1 else "JSONPlaceholder"
DOCS_URL = sys.argv[2] if len(sys.argv) > 2 else "https://jsonplaceholder.typicode.com/"
BASE_URL = sys.argv[3] if len(sys.argv) > 3 else "https://jsonplaceholder.typicode.com"


async def main() -> None:
    s = get_settings()
    print(f"target={NAME} docs={DOCS_URL} base={BASE_URL}")
    print(f"LLM provider={s.llm_provider} models={s.llm_model_smart} keys={len(s.gemini_key_list())}")
    sf = get_sessionmaker()
    blob = get_blobstore(s)
    blob.ensure_bucket()
    llm = get_llm(s)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=FakeEmbeddingClient(dim=s.embedding_dim)),
        verifier=Verifier(llm=llm),
        emitter=Emitter(),
        blobstore=blob,
    )

    async with sf() as session:
        user = m.User(email=f"realrun-{__import__('uuid').uuid4()}@vic.dev", password_hash="x")
        session.add(user)
        await session.flush()
        vendor = m.Vendor(user_id=user.id, name=NAME, docs_url=DOCS_URL,
                          sandbox_base_url=BASE_URL, auth_type="UNKNOWN")
        session.add(vendor)
        await session.flush()
        run = m.Run(vendor_id=vendor.id, status="PENDING_CONFIRM", trigger="MANUAL",
                    max_usd=2.0, max_probes=40)
        session.add(run)
        await session.commit()
        run_id, vendor_id = run.id, vendor.id

    orchestrator = RunOrchestrator(session_factory=sf, blobstore=blob, pipeline=pipeline)
    await orchestrator.execute(run_id)

    from sqlalchemy import func, select
    async with sf() as session:
        run = await session.get(m.Run, run_id)
        n_ep = (await session.execute(
            select(func.count()).select_from(m.Endpoint).where(m.Endpoint.vendor_id == vendor_id))).scalar()
        n_pr = (await session.execute(
            select(func.count()).select_from(m.ProbeResult).where(m.ProbeResult.run_id == run_id))).scalar()
        findings = (await session.execute(
            select(m.Finding).where(m.Finding.run_id == run_id))).scalars().all()
        n_art = (await session.execute(
            select(func.count()).select_from(m.GeneratedArtifact).where(m.GeneratedArtifact.run_id == run_id))).scalar()

    print("\n===== REAL RUN SUMMARY =====")
    print(f"run_id={run_id} status={run.status} cost=${run.cost_actual_usd}")
    print(f"endpoints={n_ep} probe_results={n_pr} artifacts={n_art} findings={len(findings)}")
    for f in findings:
        flag = "CONFIRMED" if f.confirmed else "rejected"
        print(f"  [{f.severity}/{flag}] {f.claim_in_docs} -> {f.observed_reality}")
    if run.error:
        print("ERROR:", run.error)


if __name__ == "__main__":
    asyncio.run(main())
