"""Trustless attestation bundles (novel). Each finding ships a signed manifest + its replay
cassette. `verify_attestation_files` checks the Ed25519 signature, that the cassette is
unmodified, and that the finding's assertion still holds offline — so anyone can independently
confirm a finding with the bundle alone, no credentials and no network.
"""

from __future__ import annotations

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from ..probe.cassette import Cassette, verify_offline


def generate_signing_key() -> str:
    raw = Ed25519PrivateKey.generate().private_bytes(
        Encoding.Raw, PrivateFormat.Raw, NoEncryption()
    )
    return base64.b64encode(raw).decode()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_attestation(finding, cassette_json: str, signing_key_b64: str) -> dict:
    """Return the bundle files (manifest.json bytes + signature/pubkey/cassette)."""
    manifest = {
        "alg": "ed25519",
        "endpoint": finding.endpoint_key,
        "outcome": finding.outcome,
        "severity": finding.severity,
        "claim_in_docs": finding.claim_in_docs,
        "observed_reality": finding.observed_reality,
        "cassette_sha256": _sha256(cassette_json),
    }
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    priv = Ed25519PrivateKey.from_private_bytes(base64.b64decode(signing_key_b64))
    signature = priv.sign(manifest_bytes)
    pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return {
        "manifest.json": manifest_bytes,
        "signature.txt": base64.b64encode(signature).decode(),
        "pubkey.txt": base64.b64encode(pub_raw).decode(),
        "cassette.json": cassette_json,
    }


def verify_attestation_files(files: dict) -> bool:
    try:
        manifest_bytes = files["manifest.json"]
        if isinstance(manifest_bytes, str):
            manifest_bytes = manifest_bytes.encode("utf-8")
        signature = base64.b64decode(_as_text(files["signature.txt"]))
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(_as_text(files["pubkey.txt"])))
        pub.verify(signature, manifest_bytes)  # raises InvalidSignature if tampered

        manifest = json.loads(manifest_bytes)
        cassette_json = _as_text(files["cassette.json"])
        if _sha256(cassette_json) != manifest["cassette_sha256"]:
            return False
        return verify_offline(Cassette.from_json(cassette_json))
    except (InvalidSignature, KeyError, ValueError):
        return False


def _as_text(value) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else value
