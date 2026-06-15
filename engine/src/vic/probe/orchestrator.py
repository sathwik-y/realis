"""Probe orchestrator — the moat. Classifies safety, synthesizes params (with chained id
harvest), probes only what's allowed, observes drift, explores it, and records a tamper-evident,
cassette-backed audit trail. Only SAFE_READ runs by default; everything else needs opt-in.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import asdict

from ..adapters.blobstore.base import BlobStore
from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from ..core.errors import BudgetExceeded
from .audit import ProbeAuditor
from .cassette import build_cassette
from .executor import ProbeExecutor, apply_auth
from .explore import explore
from .models import ProbeEndpointResult, ProbeRecord, ProbeRequest, SafetyClass
from .observe import observe
from .safety import classify
from .synth import synth_param_sets

_AUTO_RUN = {SafetyClass.SAFE_READ}
_PATH_PARAM = re.compile(r"\{([^}]+)\}")


class ProbeOrchestrator:
    def __init__(
        self,
        *,
        executor: ProbeExecutor,
        base_url: str,
        blobstore: BlobStore | None = None,
        llm: LLMClient | None = None,
    ) -> None:
        self._exec = executor
        self._base = base_url.rstrip("/")
        self._blob = blobstore
        self._llm = llm

    async def probe_endpoint(
        self,
        *,
        endpoint,
        methods_for_path: set[str],
        auth_type: str,
        credential: str | None,
        run_id,
        policy: str,
        budget: Budget,
        auditor: ProbeAuditor,
        harvested: dict | None = None,
    ) -> ProbeEndpointResult:
        safety = await classify(endpoint, methods_for_path, llm=self._llm, budget=budget)
        # Only SAFE_READ auto-runs; anything riskier needs explicit per-endpoint opt-in.
        if policy == "SKIP" or (safety not in _AUTO_RUN and policy == "READ_ONLY"):
            return ProbeEndpointResult(endpoint.key, safety.value, ran=False, records=[])

        param_sets = synth_param_sets(endpoint, harvested)
        happy = self._build_request(endpoint, param_sets[0], auth_type, credential)
        records = [await self._record_probe(endpoint, happy, auditor, run_id, budget, 1)]

        if records[0].outcome.startswith("SCHEMA_DRIFT") or \
                records[0].outcome == "PARAM_REQUIRED_BUT_UNDOCUMENTED":
            variations = [
                self._build_request(endpoint, ps, auth_type, credential) for ps in param_sets[1:]
            ]
            explored = await explore(variations=variations, executor=self._exec, budget=budget)
            for attempt, (req, resp) in enumerate(explored, start=2):
                obs = observe(endpoint, resp.status, resp.body, resp.error)
                records.append(
                    await self._persist(
                        endpoint, req.to_record(), resp, obs, auditor, run_id, attempt
                    )
                )
        return ProbeEndpointResult(endpoint.key, safety.value, ran=True, records=records)

    async def probe_run(
        self,
        *,
        endpoints: list,
        auth_type: str,
        credential: str | None,
        run_id,
        policy_of,
        budget: Budget,
        kill_switch=None,
    ) -> list[ProbeEndpointResult]:
        methods_by_path: dict[str, set[str]] = {}
        for e in endpoints:
            methods_by_path.setdefault(e.path, set()).add(e.method.upper())
        harvested = await self._harvest(endpoints, auth_type, credential, budget)
        auditor = ProbeAuditor()
        results = []
        for e in endpoints:
            if kill_switch and kill_switch(e):
                results.append(ProbeEndpointResult(e.key, "BLOCKED", ran=False, records=[]))
                continue
            try:
                results.append(await self.probe_endpoint(
                    endpoint=e, methods_for_path=methods_by_path[e.path], auth_type=auth_type,
                    credential=credential, run_id=run_id, policy=policy_of(e), budget=budget,
                    auditor=auditor, harvested=harvested))
            except BudgetExceeded:
                results.append(ProbeEndpointResult(e.key, "BLOCKED", ran=False, records=[]))
                break
        return results

    # --- internals ---

    def _build_request(self, endpoint, param_set, auth_type, credential) -> ProbeRequest:
        path = endpoint.path
        for name, value in param_set.path_params.items():
            path = path.replace("{" + name + "}", str(value))
        # The LLM sometimes infers a full URL as the path; use it as-is rather than concatenating
        # (the executor's host allowlist still guards where the request can actually go).
        url = path if path.startswith(("http://", "https://")) else self._base + path
        return ProbeRequest(
            method=endpoint.method,
            url=url,
            headers=apply_auth({}, auth_type, credential),
            query=param_set.query,
            body=param_set.body,
        )

    async def _record_probe(self, endpoint, req, auditor, run_id, budget, attempt) -> ProbeRecord:
        budget.charge_probe()
        resp = await self._exec.execute(req)
        obs = observe(endpoint, resp.status, resp.body, resp.error)
        return await self._persist(endpoint, req.to_record(), resp, obs, auditor, run_id, attempt)

    async def _persist(
        self, endpoint, request_rec, resp, obs, auditor, run_id, attempt
    ) -> ProbeRecord:
        response_rec = resp.to_record()
        prev, entry = auditor.record(request_rec, response_rec)
        cassette_key = None
        if self._blob is not None and obs.outcome != "MATCH":
            cassette = build_cassette(endpoint, request_rec, resp.status, resp.body, obs)
            cassette_key = f"cassettes/{run_id}/{uuid.uuid4()}.json"
            await asyncio.to_thread(
                self._blob.put, cassette_key, cassette.to_json().encode("utf-8"), "application/json"
            )
        return ProbeRecord(
            endpoint_key=endpoint.key, attempt_number=attempt, request=request_rec,
            response=response_rec, latency_ms=resp.latency_ms, outcome=obs.outcome,
            drifts=[asdict(d) for d in obs.drifts], prev_entry_hash=prev, entry_hash=entry,
            cassette_s3_key=cassette_key,
        )

    async def _harvest(self, endpoints, auth_type, credential, budget) -> dict:
        pool: list = []
        for e in endpoints:
            if e.method.upper() == "GET" and "{" not in e.path:
                try:
                    budget.charge_probe()
                except BudgetExceeded:
                    break
                req = self._build_request(e, synth_param_sets(e)[0], auth_type, credential)
                pool.extend(self._extract_ids((await self._exec.execute(req)).body))
        if not pool:
            return {}
        names: set[str] = set()
        for e in endpoints:
            names.update(_PATH_PARAM.findall(e.path))
        return {name: pool for name in names}

    @staticmethod
    def _extract_ids(body) -> list:
        items = body if isinstance(body, list) else [body] if isinstance(body, dict) else []
        return [
            v for it in items if isinstance(it, dict)
            for k, v in it.items() if k == "id" or k.endswith("_id")
        ]
