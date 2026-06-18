"""RunOrchestrator — drives a real run and persists everything: crawl → infer → probe → verify
→ emit, writing documents, the verified spec, endpoints, probe results, findings, and artifacts
to Postgres + the blob store, updating run status throughout.
"""

from __future__ import annotations

import logging
import pickle

from sqlalchemy import select

from ..adapters.blobstore.base import BlobStore
from ..core.budget import Budget
from ..core.clock import utcnow
from ..crawler import CrawlConfig, CrawlService, PlaywrightBrowser, RobotsPolicy
from ..crawler.models import DEFAULT_USER_AGENT
from ..db import models as m
from ..emit.bundler import zip_artifact
from ..runner.pipeline import Pipeline, PipelineResult

_log = logging.getLogger("vic.runner")


class RunOrchestrator:
    def __init__(
        self,
        *,
        session_factory,
        blobstore: BlobStore,
        pipeline: Pipeline,
        crawl_max_depth: int = 1,
        crawl_max_pages: int = 8,
    ) -> None:
        self._sf = session_factory
        self._blob = blobstore
        self._pipeline = pipeline
        self._crawl_max_depth = crawl_max_depth
        self._crawl_max_pages = crawl_max_pages

    async def execute(self, run_id, *, resume: bool = False) -> None:
        async with self._sf() as session:
            run = await session.get(m.Run, run_id)
            vendor = await session.get(m.Vendor, run.vendor_id)
            budget = Budget(
                max_usd=float(run.max_usd) if run.max_usd is not None else None,
                max_probes=run.max_probes,
            )
            try:
                run.started_at = run.started_at or utcnow()
                run.error, run.completed_at = None, None

                # Resume: if a prior attempt checkpointed its inference, skip crawl + infer and
                # continue from probe. Otherwise run from scratch, checkpointing after inference.
                resume_inferred = self._load_inferred(run_id) if resume else None
                if resume_inferred is not None:
                    run.status = "PROBING"
                    await session.commit()
                    result = await self._pipeline.run(
                        vendor_name=vendor.name,
                        base_url=vendor.sandbox_base_url or "",
                        documents=[],
                        auth_type=vendor.auth_type,
                        allowed_hosts=self._hosts(vendor),
                        budget=budget,
                        run_id=run_id,
                        resume_inferred=resume_inferred,
                    )
                else:
                    run.status = "CRAWLING"
                    await session.commit()
                    crawl = await self._crawl(vendor, run_id)
                    await self._persist_documents(session, vendor.id, run_id, crawl)

                    run.status = "PROBING"
                    await session.commit()
                    result = await self._pipeline.run(
                        vendor_name=vendor.name,
                        base_url=vendor.sandbox_base_url or "",
                        documents=crawl.documents,
                        auth_type=vendor.auth_type,
                        allowed_hosts=self._hosts(vendor),
                        budget=budget,
                        run_id=run_id,
                        on_inferred=lambda inf: self._save_inferred(run_id, inf),
                    )

                run.status = "EMITTING"
                await session.commit()
                await self._persist_results(session, vendor.id, run_id, result)

                run.status = "COMPLETED"
                run.completed_at = utcnow()
                run.cost_actual_usd = budget.spent_usd
                run.cost_breakdown = budget.breakdown()
                await session.commit()
                _log.info("run %s COMPLETED: %d findings", run_id,
                          len(result.verification.findings))
            except Exception as e:  # noqa: BLE001
                _log.exception("run %s failed", run_id)
                run.status, run.error, run.completed_at = "FAILED", str(e)[:500], utcnow()
                await session.commit()
                raise

    async def _crawl(self, vendor, run_id):
        config = CrawlConfig(
            docs_url=vendor.docs_url, max_depth=self._crawl_max_depth,
            rate_limit_rps=2, max_pages=self._crawl_max_pages,
        )
        robots = RobotsPolicy(user_agent=DEFAULT_USER_AGENT, rate_limit_rps=config.rate_limit_rps)
        async with PlaywrightBrowser(user_agent=DEFAULT_USER_AGENT) as browser:
            crawler = CrawlService(browser=browser, robots=robots, blobstore=self._blob)
            return await crawler.crawl(vendor_id=vendor.id, run_id=run_id, config=config)

    @staticmethod
    def _checkpoint_key(run_id) -> str:
        return f"runs/{run_id}/inferred.pkl"

    def _save_inferred(self, run_id, inferred) -> None:
        """Checkpoint the inference so a later resume can skip crawl + infer."""
        self._blob.put(self._checkpoint_key(run_id), pickle.dumps(inferred))

    def _load_inferred(self, run_id):
        """Load the inference checkpoint, or None if missing/unreadable (then re-run from crawl)."""
        key = self._checkpoint_key(run_id)
        if not self._blob.exists(key):
            return None
        try:
            return pickle.loads(self._blob.get(key))  # noqa: S301 — our own internal checkpoint
        except Exception:  # noqa: BLE001 — corrupt/stale checkpoint → fall back to a full re-run
            _log.warning("run %s: inference checkpoint unreadable; re-running from crawl", run_id)
            return None

    @staticmethod
    def _hosts(vendor) -> set[str]:
        # Derive the probe allowlist from every URL the user gave, including the docs URL — so a
        # vendor whose API is on a sibling subdomain (docs agify.io -> api.agify.io) works even
        # without a separate sandbox base URL.
        from urllib.parse import urlparse
        hosts = set()
        for url in (vendor.sandbox_base_url, vendor.prod_base_url, vendor.docs_url):
            if url:
                netloc = urlparse(url).netloc
                if netloc:
                    hosts.add(netloc)
        return hosts

    async def _persist_documents(self, session, vendor_id, run_id, crawl) -> None:
        for d in crawl.documents:
            session.add(m.Document(
                id=d.document_id, vendor_id=vendor_id, run_id=run_id, url=d.url,
                content_hash=d.content_hash, s3_key_html=d.s3_key_html,
                s3_key_screenshot=d.s3_key_screenshot, crawl_pass=d.crawl_pass,
            ))
        await session.commit()

    async def _persist_results(self, session, vendor_id, run_id, result: PipelineResult) -> None:
        session.add(m.InferredSpec(run_id=run_id, payload=result.inferred.spec))

        endpoint_ids: dict[str, object] = {}
        for ep in result.inferred.endpoints:
            status = result.verification.endpoint_status.get(ep.key, {})
            safety = (
                result.probe_results.get(ep.key).safety_class
                if ep.key in result.probe_results else None
            )
            unique_key = f"{vendor_id}|{ep.method}|{ep.path}"
            # Endpoints persist per vendor across runs, so re-verify by upserting on the unique key
            # rather than inserting (a duplicate key would abort the whole run).
            row = (await session.execute(
                select(m.Endpoint).where(m.Endpoint.unique_key == unique_key)
            )).scalar_one_or_none()
            if row is None:
                row = m.Endpoint(
                    vendor_id=vendor_id, method=ep.method, path=ep.path, unique_key=unique_key,
                )
                session.add(row)
            row.safety_class = safety
            row.verified_confidence = status.get("confidence")
            row.status = status.get("status")
            row.last_verified_at = utcnow()
            await session.flush()
            endpoint_ids[ep.key] = row.id

        probe_id_by_hash: dict[str, object] = {}
        for key, pr in result.probe_results.items():
            for rec in pr.records:
                row = m.ProbeResult(
                    run_id=run_id, endpoint_id=endpoint_ids[key],
                    attempt_number=rec.attempt_number, request=rec.request, response=rec.response,
                    latency_ms=rec.latency_ms, outcome=rec.outcome,
                    prev_entry_hash=rec.prev_entry_hash, entry_hash=rec.entry_hash,
                    cassette_s3_key=rec.cassette_s3_key,
                )
                session.add(row)
                await session.flush()
                probe_id_by_hash[rec.entry_hash] = row.id

        for f in result.verification.findings:
            session.add(m.Finding(
                run_id=run_id, endpoint_id=endpoint_ids.get(f.endpoint_key),
                severity=f.severity, claim_in_docs=f.claim_in_docs,
                observed_reality=f.observed_reality, suggested_correction=f.suggested_correction,
                llm_explanation=f.llm_explanation, confirmed=f.confirmed,
                adversarial_votes=f.adversarial_votes,
                observed_reality_probe_ids=[
                    probe_id_by_hash[h] for h in f.probe_entry_hashes if h in probe_id_by_hash
                ],
            ))

        for artifact in result.emission.artifacts:
            # Each artifact is a multi-file tree, so it gets its own zip to be downloadable —
            # presigning a bare prefix key would 404.
            key = f"artifacts/{run_id}/{artifact.type.lower()}.zip"
            self._blob.put(key, zip_artifact(artifact), "application/zip")
            session.add(m.GeneratedArtifact(
                run_id=run_id, artifact_type=artifact.type,
                s3_key=key, version_tag="0.1.0",
            ))
        self._blob.put(f"artifacts/{run_id}/bundle.zip", result.emission.zip_bytes,
                       "application/zip")
        session.add(m.GeneratedArtifact(
            run_id=run_id, artifact_type="ZIP_BUNDLE",
            s3_key=f"artifacts/{run_id}/bundle.zip", version_tag="0.1.0",
        ))
        await session.commit()
