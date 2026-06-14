"""Credential encryption interface. Local impl = AES-256-GCM envelope; prod = AWS KMS.

Both implement the byte format in `contracts/envelope.md`, so a credential encrypted by the
Java control plane decrypts here and vice versa.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class KeyManager(ABC):
    @abstractmethod
    def encrypt(self, user_id: str, plaintext: bytes) -> bytes:
        """Return the envelope blob for `sandbox_credentials.encrypted_payload`."""

    @abstractmethod
    def decrypt(self, user_id: str, blob: bytes) -> bytes: ...

    @property
    @abstractmethod
    def key_id(self) -> str:
        """Value recorded in `sandbox_credentials.kms_key_id`."""
