import json
from types import SimpleNamespace

from vic.emit.attestation import build_attestation, generate_signing_key, verify_attestation_files
from vic.inference.models import FieldCandidate
from vic.probe.cassette import build_cassette
from vic.probe.observe import observe


def _cassette_json():
    ep = SimpleNamespace(response_fields=[FieldCandidate("id", "integer")])
    obs = observe(ep, 200, {"id": "u_1"})  # type drift: docs say integer, got string
    cas = build_cassette(
        ep, {"method": "GET", "url": "http://v/users", "headers": {}, "body": None},
        200, {"id": "u_1"}, obs,
    )
    return cas.to_json()


def _finding():
    return SimpleNamespace(
        endpoint_key="GET /users", outcome="SCHEMA_DRIFT_TYPE", severity="MAJOR",
        claim_in_docs="id is integer", observed_reality="id is string",
    )


def test_build_and_verify():
    files = build_attestation(_finding(), _cassette_json(), generate_signing_key())
    assert verify_attestation_files(files)


def test_tampered_cassette_fails():
    files = build_attestation(_finding(), _cassette_json(), generate_signing_key())
    data = json.loads(files["cassette.json"])
    data["response_body"] = {"id": 1}  # change response so the hash no longer matches
    files["cassette.json"] = json.dumps(data)
    assert not verify_attestation_files(files)


def test_tampered_manifest_breaks_signature():
    files = build_attestation(_finding(), _cassette_json(), generate_signing_key())
    files["manifest.json"] = files["manifest.json"].replace(b"MAJOR", b"MINOR")
    assert not verify_attestation_files(files)
