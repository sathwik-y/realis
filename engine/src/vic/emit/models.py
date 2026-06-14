"""Emitter output shapes."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Artifact:
    # PYTHON_SDK | TYPESCRIPT_SDK | JAVA_SDK | MCP_SERVER | TEST_SUITE | FINDINGS_MD |
    # OPENAPI_SPEC | CI_WORKFLOW | ATTESTATION_BUNDLE
    type: str
    files: dict = field(default_factory=dict)  # relpath -> str | bytes


@dataclass
class EmissionResult:
    artifacts: list
    zip_bytes: bytes

    def by_type(self, artifact_type: str) -> Artifact | None:
        return next((a for a in self.artifacts if a.type == artifact_type), None)
