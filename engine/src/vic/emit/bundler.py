"""Zip the generated artifacts into a single downloadable bundle."""

from __future__ import annotations

import io
import zipfile

from .models import Artifact


def bundle_artifacts(artifacts: list[Artifact]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for artifact in artifacts:
            for relpath, content in artifact.files.items():
                data = content if isinstance(content, bytes) else str(content).encode("utf-8")
                zf.writestr(relpath, data)
    return buf.getvalue()
