from ...config import Settings, get_settings
from .base import KeyManager
from .local_envelope import LocalEnvelopeKeyManager


def get_keymanager(settings: Settings | None = None) -> KeyManager:
    s = settings or get_settings()
    return LocalEnvelopeKeyManager(s.master_key)


__all__ = ["KeyManager", "LocalEnvelopeKeyManager", "get_keymanager"]
