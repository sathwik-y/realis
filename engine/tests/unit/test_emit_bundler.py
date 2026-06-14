import io
import zipfile

from vic.emit.bundler import bundle_artifacts
from vic.emit.models import Artifact


def test_bundle_writes_all_files():
    artifacts = [
        Artifact("FINDINGS_MD", {"findings.md": "# hi"}),
        Artifact("OPENAPI_SPEC", {"openapi.yaml": "openapi: 3.1.0"}),
        Artifact("ATTESTATION_BUNDLE", {"attestations/x/manifest.json": b"{}"}),
    ]
    zf = zipfile.ZipFile(io.BytesIO(bundle_artifacts(artifacts)))
    names = set(zf.namelist())
    assert {"findings.md", "openapi.yaml", "attestations/x/manifest.json"} <= names
    assert zf.read("findings.md") == b"# hi"
