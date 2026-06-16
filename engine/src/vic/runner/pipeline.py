"""The run pipeline: infer → probe → verify → emit, over already-crawled documents. The crawl
stage (Playwright) is run separately by the worker and its documents passed in here, so the core
pipeline is fully testable against a fake vendor with no network.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from ..adapters.blobstore.base import BlobStore
from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from ..crawler.models import CrawledDocument
from ..emit.emitter import Emitter
from ..emit.models import EmissionResult
from ..inference.engine import InferenceEngine
from ..inference.models import InferenceResult
from ..probe.executor import ProbeExecutor
from ..probe.orchestrator import ProbeOrchestrator
from ..verify.models import VerificationResult
from ..verify.verifier import Verifier


@dataclass
class PipelineResult:
    inferred: InferenceResult
    probe_results: dict
    verification: VerificationResult
    emission: EmissionResult


class Pipeline:
    def __init__(
        self,
        *,
        llm: LLMClient,
        inference: InferenceEngine,
        verifier: Verifier,
        emitter: Emitter,
        blobstore: BlobStore | None = None,
        progress: Callable[[str], None] | None = None,
    ) -> None:
        self._llm = llm
        self._inference = inference
        self._verifier = verifier
        self._emitter = emitter
        self._blob = blobstore
        self._progress = progress or (lambda _stage: None)

    async def run(
        self,
        *,
        vendor_name: str,
        base_url: str,
        documents: list[CrawledDocument],
        auth_type: str = "UNKNOWN",
        credential: str | None = None,
        allowed_hosts: set[str],
        transport: httpx.AsyncBaseTransport | None = None,
        budget: Budget,
        policy_of: Callable | None = None,
        run_id=None,
        adversarial_n: int = 1,
        resume_inferred: InferenceResult | None = None,
        on_inferred: Callable[[InferenceResult], None] | None = None,
    ) -> PipelineResult:
        run_id = run_id or uuid.uuid4()

        # Resume: a checkpointed inference is reused, so crawl + infer are skipped and the run
        # continues from probe. A fresh run infers, then hands the result to on_inferred to save.
        if resume_inferred is not None:
            inferred = resume_inferred
        else:
            self._progress("INFERRING")
            inferred = await self._inference.infer(
                vendor_name=vendor_name, documents=documents, budget=budget
            )
            if on_inferred is not None:
                on_inferred(inferred)

        self._progress("PROBING")
        executor = ProbeExecutor(allowed_hosts=allowed_hosts, transport=transport)
        # Heuristic-only safety (llm=None) — fewer LLM calls; LLM can only tighten anyway.
        prober = ProbeOrchestrator(
            executor=executor, base_url=base_url, blobstore=self._blob, llm=None
        )
        results = await prober.probe_run(
            endpoints=inferred.endpoints, auth_type=auth_type, credential=credential,
            run_id=run_id, policy_of=policy_of or (lambda e: "READ_ONLY"), budget=budget,
        )
        probe_results = {r.endpoint_key: r for r in results}

        self._progress("VERIFYING")
        verification = await self._verifier.verify(
            inferred_spec=inferred.spec, endpoints=inferred.endpoints,
            probe_results=probe_results, budget=budget, adversarial_n=adversarial_n,
        )

        self._progress("EMITTING")
        emission = self._emitter.emit(
            vendor_name=vendor_name, final_spec=verification.final_spec,
            findings=verification.findings, cassettes={},
        )
        return PipelineResult(
            inferred=inferred, probe_results=probe_results,
            verification=verification, emission=emission,
        )
