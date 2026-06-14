import base64
import os

import pytest

from vic.adapters.keymanager.local_envelope import LocalEnvelopeKeyManager
from vic.core.errors import DecryptionError

KEY = base64.b64encode(os.urandom(32)).decode()


def test_roundtrip():
    km = LocalEnvelopeKeyManager(KEY)
    blob = km.encrypt("user-1", b"super-secret-sandbox-key")
    assert km.decrypt("user-1", blob) == b"super-secret-sandbox-key"


def test_decrypt_with_wrong_user_fails():
    km = LocalEnvelopeKeyManager(KEY)
    blob = km.encrypt("user-1", b"x")
    with pytest.raises(DecryptionError):
        km.decrypt("user-2", blob)


def test_tampered_blob_detected():
    km = LocalEnvelopeKeyManager(KEY)
    blob = bytearray(km.encrypt("u", b"hello world"))
    blob[-1] ^= 0xFF
    with pytest.raises(DecryptionError):
        km.decrypt("u", bytes(blob))


def test_wrong_master_key_fails():
    km1 = LocalEnvelopeKeyManager(KEY)
    km2 = LocalEnvelopeKeyManager(base64.b64encode(os.urandom(32)).decode())
    blob = km1.encrypt("u", b"x")
    with pytest.raises(DecryptionError):
        km2.decrypt("u", blob)


def test_header_matches_contract():
    km = LocalEnvelopeKeyManager(KEY)
    blob = km.encrypt("u", b"x")
    assert blob[:2] == b"VC"
    assert blob[2] == 1  # version
    assert blob[3] == 1  # scheme = local
    assert km.key_id == "local-v1"


def test_each_encryption_is_unique():
    km = LocalEnvelopeKeyManager(KEY)
    assert km.encrypt("u", b"same") != km.encrypt("u", b"same")  # fresh DEK + nonces


def test_bad_key_length_rejected():
    with pytest.raises(ValueError):
        LocalEnvelopeKeyManager(base64.b64encode(os.urandom(16)).decode())
