"""Zip the generated artifacts into a single downloadable bundle."""

from __future__ import annotations

import io
import zipfile

from .models import Artifact


def _write_files(zf: zipfile.ZipFile, artifact: Artifact) -> None:
    for relpath, content in artifact.files.items():
        data = content if isinstance(content, bytes) else str(content).encode("utf-8")
        zf.writestr(relpath, data)


def bundle_artifacts(artifacts: list[Artifact]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for artifact in artifacts:
            _write_files(zf, artifact)
    return buf.getvalue()


def zip_artifact(artifact: Artifact) -> bytes:
    """Zip a single artifact's file tree into one downloadable object. Individual artifacts are
    multi-file (e.g. a PYTHON_SDK is a package), so each needs its own archive to download."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        _write_files(zf, artifact)
    return buf.getvalue()
