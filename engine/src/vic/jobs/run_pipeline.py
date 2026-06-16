"""RUN_PIPELINE / SCHEDULED_RERUN job handlers — build the live clients and drive the
RunOrchestrator. A scheduled job carries only a vendor_id, so the engine creates the run row
(trigger SCHEDULED, budget from settings ceilings) before driving it like a manual run.
"""

from __future__ import annotations

import uuid

from ..adapters.blobstore import get_blobstore
from ..adapters.embeddings import get_embeddings
from ..adapters.keymanager import get_keymanager
from ..adapters.llm import build_client, get_llm
from ..adapters.llm.pool import PooledLLMClient
from ..config import Settings, get_settings
from ..db import models as m
from ..db.base import get_sessionmaker
from ..emit.emitter import Emitter
from ..inference.engine import InferenceEngine
from ..runner.orchestrator import RunOrchestrator
from ..runner.pipeline import Pipeline
from ..verify.verifier import Verifier


async def resolve_user_llm_keys(session_factory, run_id, keymanager) -> list[tuple[str, str, str]]:
    """Decrypt the run owner's active bring-your-own LLM keys as ``(provider, key, model)``
    tuples, oldest first. The active set is the engine's rotation pool; an empty list means the
    user has none and the engine falls back to its configured provider."""
    from sqlalchemy import select

    async with session_factory() as session:
        run = await session.get(m.Run, run_id)
        vendor = await session.get(m.Vendor, run.vendor_id)
        rows = (
            await session.execute(
                select(m.UserLlmKey)
                .where(m.UserLlmKey.user_id == vendor.user_id, m.UserLlmKey.is_active.is_(True))
                .order_by(m.UserLlmKey.created_at)
            )
        ).scalars().all()
        out: list[tuple[str, str, str]] = []
        for r in rows:
            key = keymanager.decrypt(str(vendor.user_id), bytes(r.key_encrypted)).decode("utf-8")
            out.append((r.provider, key, r.model))
        return out


async def handle_run_pipeline(payload: dict, settings: Settings | None = None) -> None:
    s = settings or get_settings()
    run_id = uuid.UUID(payload["run_id"])

    blob = get_blobstore(s)
    blob.ensure_bucket()
    user_keys = await resolve_user_llm_keys(get_sessionmaker(), run_id, get_keymanager(s))
    if user_keys:
        clients = [build_client(provider, key, model) for provider, key, model in user_keys]
        llm = PooledLLMClient(clients)
    else:
        llm = get_llm(s)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=get_embeddings(s)),
        verifier=Verifier(llm=llm),
        emitter=Emitter(),
        blobstore=blob,
    )
    orchestrator = RunOrchestrator(
        session_factory=get_sessionmaker(), blobstore=blob, pipeline=pipeline,
        crawl_max_depth=s.crawl_max_depth, crawl_max_pages=s.crawl_max_pages,
    )
    await orchestrator.execute(run_id, resume=bool(payload.get("resume", False)))


async def create_scheduled_run(session_factory, vendor_id, settings: Settings) -> uuid.UUID:
    """Insert a SCHEDULED run row for a vendor and return its id."""
    async with session_factory() as session:
        run = m.Run(
            vendor_id=vendor_id, trigger="SCHEDULED", status="PENDING_CONFIRM",
            max_usd=settings.scheduled_max_usd, max_probes=settings.scheduled_max_probes,
        )
        session.add(run)
        await session.flush()
        vendor = await session.get(m.Vendor, vendor_id)
        if vendor is not None:
            vendor.last_run_id = run.id  # so the vendor page surfaces scheduled runs too
        await session.commit()
        return run.id


async def handle_scheduled_rerun(payload: dict, settings: Settings | None = None) -> None:
    s = settings or get_settings()
    vendor_id = uuid.UUID(payload["vendor_id"])
    run_id = await create_scheduled_run(get_sessionmaker(), vendor_id, s)
    await handle_run_pipeline({"run_id": str(run_id)}, s)
