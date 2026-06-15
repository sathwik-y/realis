"""PUBLISH_FINDING job handler — promote a private finding to the public index."""

from __future__ import annotations

import uuid

from ..adapters.blobstore import get_blobstore
from ..adapters.embeddings import get_embeddings
from ..adapters.llm import get_llm
from ..config import Settings, get_settings
from ..db.base import get_sessionmaker
from ..public.indexer import PublicIndexer


async def handle_publish_finding(payload: dict, settings: Settings | None = None) -> None:
    s = settings or get_settings()
    finding_id = uuid.UUID(payload["finding_id"])

    blob = get_blobstore(s)
    blob.ensure_bucket()
    indexer = PublicIndexer(
        session_factory=get_sessionmaker(), blobstore=blob,
        embeddings=get_embeddings(s), llm=get_llm(s), signing_key=s.attestation_key,
    )
    await indexer.publish(finding_id)
