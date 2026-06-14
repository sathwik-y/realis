import io
import zipfile
from types import SimpleNamespace

from _emit_fixtures import VERIFIED_SPEC

from vic.emit.attestation import verify_attestation_files
from vic.emit.emitter import Emitter
from vic.inference.models import FieldCandidate
from vic.probe.cassette import build_cassette
from vic.probe.observe import observe
from vic.verify.models import Finding


def _cassette_json():
    ep = SimpleNamespace(response_fields=[FieldCandidate("id", "integer")])
    obs = observe(ep, 200, {"id": "u_1"})
    cas = build_cassette(
        ep, {"method": "GET", "url": "http://v/users", "headers": {}, "body": None},
        200, {"id": "u_1"}, obs,
    )
    return cas.to_json()


def _finding():
    return Finding(
        "GET /users", "MAJOR", "SCHEMA_DRIFT_TYPE", "id is integer", "id is string", "fix", "exp",
        {"field": "id", "kind": "TYPE", "expected": "integer", "actual": "string"},
        [], ["cassettes/run/1.json"], confirmed=True,
    )


def test_emit_produces_all_artifacts_and_verifiable_attestation():
    result = Emitter().emit(
        vendor_name="Acme", final_spec=VERIFIED_SPEC, findings=[_finding()],
        cassettes={"cassettes/run/1.json": _cassette_json()},
    )
    types = {a.type for a in result.artifacts}
    assert {
        "PYTHON_SDK", "TYPESCRIPT_SDK", "JAVA_SDK", "MCP_SERVER", "TEST_SUITE",
        "CI_WORKFLOW", "FINDINGS_MD", "OPENAPI_SPEC", "ATTESTATION_BUNDLE",
    } <= types

    names = zipfile.ZipFile(io.BytesIO(result.zip_bytes)).namelist()
    assert any(n.startswith("python_sdk/") for n in names)
    assert any(n.startswith("mcp_server/") for n in names)
    assert any(n.startswith("attestations/") for n in names)

    # the emitted attestation independently verifies (signature + cassette + offline assertion)
    att = result.by_type("ATTESTATION_BUNDLE")
    bundle = {k.split("/", 2)[2]: v for k, v in att.files.items()}
    assert verify_attestation_files(bundle)
