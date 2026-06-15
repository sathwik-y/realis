"""Engine HTTP app. One process serves /health and runs the queue-consume loop in its lifespan.

The handler registry grows as later phases add job types (RUN_PIPELINE, REPROBE_ENDPOINT, ...).
"""

from __future__ import annotations

import asyncio
import functools
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from .adapters.blobstore import get_blobstore
from .adapters.embeddings import get_embeddings
from .adapters.jobqueue import get_jobqueue
from .config import Settings, get_settings
from .db import get_engine
from .jobs.ping import handle_ping
from .jobs.publish_finding import handle_publish_finding
from .jobs.run_pipeline import handle_run_pipeline, handle_scheduled_rerun
from .worker import Handler, Worker

logging.basicConfig(level=logging.INFO)
_log = logging.getLogger("vic.app")


def build_handlers(settings: Settings) -> dict[str, Handler]:
    return {
        "PING": functools.partial(handle_ping, settings=settings),
        "RUN_PIPELINE": functools.partial(handle_run_pipeline, settings=settings),
        "SCHEDULED_RERUN": functools.partial(handle_scheduled_rerun, settings=settings),
        "PUBLISH_FINDING": functools.partial(handle_publish_finding, settings=settings),
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    try:
        await asyncio.to_thread(get_blobstore(settings).ensure_bucket)
    except Exception:
        _log.exception("could not ensure blob bucket (continuing)")

    queue = get_jobqueue(settings)
    worker = Worker(queue, build_handlers(settings), settings.poll_block_ms)
    task = asyncio.create_task(worker.run_forever())
    app.state.worker = worker
    try:
        yield
    finally:
        worker.stop()
        try:
            await asyncio.wait_for(task, timeout=10)
        except TimeoutError:
            task.cancel()
        await queue.close()


app = FastAPI(title="vic-engine", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "engine", "app": get_settings().app_name}


@app.post("/internal/embed")
async def internal_embed(payload: dict) -> dict:
    """Embed a query string for the control plane's semantic search (Java never calls an LLM)."""
    vec = (await get_embeddings(get_settings()).embed([payload.get("text", "")]))[0]
    return {"embedding": vec}


@app.post("/internal/verify-attestation")
async def internal_verify_attestation(files: dict) -> dict:
    """Verify an uploaded attestation bundle with the one canonical verifier (no crypto in Java)."""
    from .emit.attestation import verify_attestation_files

    return {"valid": verify_attestation_files(files)}


@app.post("/internal/presign")
async def internal_presign(payload: dict) -> dict:
    """Presign a blob GET so the control plane can hand the browser a direct download URL."""
    s = get_settings()
    url = get_blobstore(s).presign_get(payload["key"], int(payload.get("expires_s", 3600)))
    return {"url": url}


@app.get("/ready")
async def ready() -> dict:
    checks: dict[str, str] = {}
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception as e:  # noqa: BLE001 — readiness reports, never raises
        checks["db"] = f"error: {type(e).__name__}"
    ok = all(v == "ok" for v in checks.values())
    return {"status": "ok" if ok else "degraded", "checks": checks}
