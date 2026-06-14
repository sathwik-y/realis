"""Top-level emitter — runs every generator and zips the result. Attestation bundles are built
for confirmed findings whose replay cassette is available.
"""

from __future__ import annotations

from .attestation import build_attestation, generate_signing_key
from .bundler import bundle_artifacts
from .findings_md import emit_findings_md
from .java_sdk import emit_java_sdk
from .mcp_server import emit_mcp_server
from .models import Artifact, EmissionResult
from .openapi_out import emit_openapi
from .python_sdk import emit_python_sdk
from .tests_gen import emit_tests
from .typescript_sdk import emit_typescript_sdk


def _prefix(prefix: str, files: dict) -> dict:
    return {f"{prefix}/{k}": v for k, v in files.items()}


class Emitter:
    def __init__(self, *, signing_key_b64: str | None = None) -> None:
        self._key = signing_key_b64 or generate_signing_key()

    def emit(self, *, vendor_name: str, final_spec: dict, findings: list,
             cassettes: dict | None = None) -> EmissionResult:
        cassettes = cassettes or {}
        artifacts = [
            Artifact("PYTHON_SDK", _prefix("python_sdk", emit_python_sdk(final_spec))),
            Artifact("TYPESCRIPT_SDK", _prefix("typescript_sdk", emit_typescript_sdk(final_spec))),
            Artifact("JAVA_SDK", _prefix("java_sdk", emit_java_sdk(final_spec))),
            Artifact("MCP_SERVER", _prefix("mcp_server", emit_mcp_server(final_spec))),
        ]
        test_files = emit_tests(final_spec)
        artifacts.append(Artifact(
            "TEST_SUITE", {k: v for k, v in test_files.items() if not k.startswith(".github")}))
        artifacts.append(Artifact(
            "CI_WORKFLOW", {k: v for k, v in test_files.items() if k.startswith(".github")}))
        artifacts.append(Artifact("FINDINGS_MD", emit_findings_md(findings, vendor_name)))
        artifacts.append(Artifact("OPENAPI_SPEC", emit_openapi(final_spec)))

        attestations: dict = {}
        for i, finding in enumerate(findings):
            if not getattr(finding, "confirmed", True) or not finding.cassette_s3_keys:
                continue
            cassette_json = cassettes.get(finding.cassette_s3_keys[0])
            if not cassette_json:
                continue
            slug = f"{i}_{finding.outcome}"
            for relpath, content in build_attestation(finding, cassette_json, self._key).items():
                attestations[f"attestations/{slug}/{relpath}"] = content
        if attestations:
            artifacts.append(Artifact("ATTESTATION_BUNDLE", attestations))

        return EmissionResult(artifacts=artifacts, zip_bytes=bundle_artifacts(artifacts))
