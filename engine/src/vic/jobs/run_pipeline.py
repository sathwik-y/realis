"""RUN_PIPELINE job handler — builds the live clients and drives the RunOrchestrator for a run."""

from __future__ import annotations

import uuid

from ..adapters.blobstore import get_blobstore
from ..adapters.embeddings import get_embeddings
from ..adapters.llm import get_llm
from ..config import Settings, get_settings
from ..db.base import get_sessionmaker
from ..emit.emitter import Emitter
from ..inference.engine import InferenceEngine
from ..runner.orchestrator import RunOrchestrator
from ..runner.pipeline import Pipeline
from ..verify.verifier import Verifier


async def handle_run_pipeline(payload: dict, settings: Settings | None = None) -> None:
    s = settings or get_settings()
    run_id = uuid.UUID(payload["run_id"])

    blob = get_blobstore(s)
    blob.ensure_bucket()
    llm = get_llm(s)
    pipeline = Pipeline(
        llm=llm,
        inference=InferenceEngine(llm=llm, embeddings=get_embeddings(s)),
        verifier=Verifier(llm=llm),
        emitter=Emitter(),
        blobstore=blob,
    )
    orchestrator = RunOrchestrator(
        session_factory=get_sessionmaker(), blobstore=blob, pipeline=pipeline
    )
    await orchestrator.execute(run_id)
