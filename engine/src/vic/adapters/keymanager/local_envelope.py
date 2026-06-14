"""Local envelope encryption — the scheme=0x01 path of contracts/envelope.md.

A fresh 32-byte DEK encrypts the plaintext; the master key wraps the DEK. The user id is the
AAD on both GCM operations, binding a ciphertext to its owner.
"""

from __future__ import annotations

import base64
import os
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ...core.errors import DecryptionError
from .base import KeyManager

_MAGIC = b"VC"
_VERSION = 1
_SCHEME_LOCAL = 1


class LocalEnvelopeKeyManager(KeyManager):
    def __init__(self, master_key_b64: str) -> None:
        if not master_key_b64:
            raise ValueError("MASTER_KEY is not set")
        master = base64.b64decode(master_key_b64)
        if len(master) != 32:
            raise ValueError(f"MASTER_KEY must decode to 32 bytes, got {len(master)}")
        self._master = master

    @property
    def key_id(self) -> str:
        return "local-v1"

    def encrypt(self, user_id: str, plaintext: bytes) -> bytes:
        aad = user_id.encode("utf-8")
        dek = os.urandom(32)
        data_nonce = os.urandom(12)
        data_ct = AESGCM(dek).encrypt(data_nonce, plaintext, aad)

        dek_nonce = os.urandom(12)
        wrapped = AESGCM(self._master).encrypt(dek_nonce, dek, aad)  # 48 bytes
        wrapped_full = dek_nonce + wrapped  # 60 bytes

        header = _MAGIC + bytes([_VERSION, _SCHEME_LOCAL]) + struct.pack(">H", len(wrapped_full))
        return header + wrapped_full + data_nonce + data_ct

    def decrypt(self, user_id: str, blob: bytes) -> bytes:
        try:
            if blob[:2] != _MAGIC:
                raise DecryptionError("bad magic")
            version, scheme = blob[2], blob[3]
            if version != _VERSION or scheme != _SCHEME_LOCAL:
                raise DecryptionError(f"unsupported version/scheme {version}/{scheme}")
            (wrapped_len,) = struct.unpack(">H", blob[4:6])
            off = 6
            wrapped_full = blob[off : off + wrapped_len]
            off += wrapped_len
            data_nonce = blob[off : off + 12]
            data_ct = blob[off + 12 :]

            dek_nonce, wrapped = wrapped_full[:12], wrapped_full[12:]
            aad = user_id.encode("utf-8")
            dek = AESGCM(self._master).decrypt(dek_nonce, wrapped, aad)
            return AESGCM(dek).decrypt(data_nonce, data_ct, aad)
        except (InvalidTag, IndexError, struct.error) as e:
            raise DecryptionError("could not decrypt credential envelope") from e
