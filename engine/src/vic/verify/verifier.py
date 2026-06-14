"""Verifier — reconcile probe results against the inferred spec, produce findings (adversarially
verified), calibrate confidence, and finalize the spec.
"""

from __future__ import annotations

from ..adapters.llm.base import LLMClient
from ..core.budget import Budget
from .adversarial import verify_findings
from .calibration import apply_isotonic
from .calibrator import compute_status, raw_confidence
from .finalize import finalize_spec
from .findings import generate_findings
from .models import VerificationResult


class Verifier:
    def __init__(
        self, *, llm: LLMClient | None = None, calibration_model: list | None = None
    ) -> None:
        self._llm = llm
        self._calib = calibration_model

    async def verify(
        self,
        *,
        inferred_spec: dict,
        endpoints: list,
        probe_results: dict,
        budget: Budget,
        adversarial_n: int = 3,
    ) -> VerificationResult:
        samples: list[tuple[float, float]] = []
        endpoint_status: dict = {}
        findings: list = []

        for endpoint in endpoints:
            probe_result = probe_results.get(endpoint.key)
            status = compute_status(endpoint, probe_result)
            raw = raw_confidence(endpoint, status, probe_result)
            calibrated = apply_isotonic(self._calib, raw) if self._calib else raw
            endpoint_status[endpoint.key] = {
                "status": status,
                "confidence": round(max(0.0, min(1.0, calibrated)), 3),
            }
            if probe_result and probe_result.ran and probe_result.records:
                matched = 1.0 if probe_result.records[0].outcome == "MATCH" else 0.0
                samples.append((endpoint.confidence, matched))
                findings.extend(generate_findings(endpoint, probe_result))

        if self._llm and findings:
            findings = await verify_findings(findings, self._llm, budget, n=adversarial_n)

        final_spec = finalize_spec(inferred_spec, endpoint_status, findings)
        return VerificationResult(
            final_spec=final_spec,
            endpoint_status=endpoint_status,
            findings=findings,
            calibration_samples=samples,
        )
