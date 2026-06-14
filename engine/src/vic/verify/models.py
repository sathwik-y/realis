"""Verification data shapes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Finding:
    endpoint_key: str
    severity: str          # INFO | MINOR | MAJOR | CRITICAL
    outcome: str
    claim_in_docs: str
    observed_reality: str
    suggested_correction: str
    llm_explanation: str
    drift: dict | None
    probe_entry_hashes: list
    cassette_s3_keys: list
    confirmed: bool = True
    adversarial_votes: dict | None = None


@dataclass
class VerificationResult:
    final_spec: dict
    endpoint_status: dict           # key -> {"status": ..., "confidence": ...}
    findings: list                  # all findings, each with a `confirmed` flag
    calibration_samples: list       # [(predicted, actual), ...]

    @property
    def confirmed_findings(self) -> list:
        return [f for f in self.findings if f.confirmed]
