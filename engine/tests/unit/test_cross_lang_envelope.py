"""Proves the Python envelope is byte-compatible with the Java EnvelopeCrypto. Credentials are
encrypted by the Java control plane and decrypted here at probe time, so the formats must match.

KEY = base64 of bytes 0..31. JAVA_BLOB was produced by app-api's CrossLangEnvelopeTest.
"""

import base64

from vic.adapters.keymanager.local_envelope import LocalEnvelopeKeyManager

KEY = base64.b64encode(bytes(range(32))).decode()
JAVA_BLOB = (
    "VkMBAQA8tw9DGXPCCqbeDo3FCHrCf56xuach4x6SUgQLdZcuDT6WmilvjlG+vvE67OWGnBWi7pxk0KgEL4Yo"
    "cKrpxYmDLQo481EGsuoCYwJVVnMXcvjrpaXUBBfU2XYcciuizV1DxpoyUGW4EAIYIgp+yho="
)


def test_python_decrypts_java_produced_blob():
    km = LocalEnvelopeKeyManager(KEY)
    plaintext = km.decrypt("user-xyz", base64.b64decode(JAVA_BLOB))
    assert plaintext == b"sk_live_java_made_this"
