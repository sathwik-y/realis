"""Promote a private finding to the public index: redact → screen → embed → attest → insert.

The published record carries a pgvector embedding for semantic search and, when the finding has a
probe cassette, a sanitized Ed25519 attestation bundle so anyone can verify the discrepancy
offline. Screening that denies, or a finding already promoted, is a no-op.
"""

from __future__ import annotations

import io
import json
import logging
import zipfile

from ..adapters.blobstore.base import BlobStore
from ..adapters.embeddings.base import EmbeddingClient
from ..adapters.llm.base import LLMClient
from ..db import models as m
from ..emit.attestation import build_attestation, generate_signing_key
from .moderation import redact, screen

_log = logging.getLogger("vic.public")


class _AttFinding:
    """Minimal shape build_attestation reads (so we can attest a DB finding)."""

    def __init__(self, *, endpoint_key, outcome, severity, claim_in_docs, observed_reality):
        self.endpoint_key = endpoint_key
        self.outcome = outcome
        self.severity = severity
        self.claim_in_docs = claim_in_docs
        self.observed_reality = observed_reality


def _zip_files(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content if isinstance(content, bytes) else str(content).encode())
    return buf.getvalue()


class PublicIndexer:
    def __init__(
        self,
        *,
        session_factory,
        blobstore: BlobStore,
        embeddings: EmbeddingClient,
        llm: LLMClient,
        signing_key: str = "",
    ) -> None:
        self._sf = session_factory
        self._blob = blobstore
        self._embeddings = embeddings
        self._llm = llm
        self._signing_key = signing_key or generate_signing_key()

    async def publish(self, finding_id):
        async with self._sf() as session:
            finding = await session.get(m.Finding, finding_id)
            if finding is None:
                return None
            if finding.public_finding_id is not None:
                return finding.public_finding_id  # idempotent

            endpoint = await session.get(m.Endpoint, finding.endpoint_id)
            run = await session.get(m.Run, finding.run_id)
            vendor = await session.get(m.Vendor, run.vendor_id)

            redacted_claim = redact(finding.claim_in_docs)
            redacted_observed = redact(finding.observed_reality)

            verdict = await screen(self._llm, claim=redacted_claim, observed=redacted_observed)
            if not verdict.allowed:
                _log.info("finding %s denied by moderation: %s", finding_id, verdict.reason)
                return None

            text = " ".join(filter(None, [
                vendor.name, endpoint.method, endpoint.path, redacted_claim, redacted_observed,
            ]))
            embedding = (await self._embeddings.embed([text]))[0]

            attestation = await self._build_attestation(
                session, finding, endpoint, redacted_claim, redacted_observed
            )

            public = m.PublicFinding(
                source_finding_id=finding.id, vendor_name=vendor.name,
                endpoint_method=endpoint.method, endpoint_path=endpoint.path,
                severity=finding.severity, redacted_claim_docs=redacted_claim,
                redacted_observed_reality=redacted_observed,
                reproduction_steps=finding.suggested_correction, embedding=embedding,
                attestation_signature=attestation["signature"] if attestation else None,
                attestation_pubkey=attestation["pubkey"] if attestation else None,
            )
            session.add(public)
            await session.flush()  # assigns public.id

            if attestation:
                key = f"attestations/public/{public.id}.zip"
                self._blob.put(key, attestation["zip"], "application/zip")
                public.attestation_s3_key = key

            finding.public_finding_id = public.id
            finding.user_status = "PROMOTED_PUBLIC"
            await session.commit()
            _log.info("published finding %s as public %s", finding_id, public.id)
            return public.id

    async def _build_attestation(
        self, session, finding, endpoint, redacted_claim, redacted_observed
    ) -> dict | None:
        cassette_key = None
        for probe_id in finding.observed_reality_probe_ids or []:
            probe = await session.get(m.ProbeResult, probe_id)
            if probe and probe.cassette_s3_key:
                cassette_key = probe.cassette_s3_key
                break
        if cassette_key is None:
            return None

        cassette_json = self._blob.get(cassette_key).decode("utf-8")
        outcome = json.loads(cassette_json).get("assertion", {}).get("outcome", "")
        att_finding = _AttFinding(
            endpoint_key=f"{endpoint.method} {endpoint.path}", outcome=outcome,
            severity=finding.severity, claim_in_docs=redacted_claim,
            observed_reality=redacted_observed,
        )
        files = build_attestation(att_finding, cassette_json, self._signing_key)
        return {
            "zip": _zip_files(files),
            "signature": files["signature.txt"],
            "pubkey": files["pubkey.txt"],
        }
