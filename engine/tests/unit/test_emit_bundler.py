import io
import zipfile

from vic.emit.bundler import bundle_artifacts, zip_artifact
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


def test_zip_artifact_roundtrips_one_artifacts_files():
    # A single artifact (a multi-file tree) zips to one downloadable object — str and bytes both.
    art = Artifact("PYTHON_SDK", {"vic_sdk/__init__.py": "x = 1\n", "vic_sdk/client.py": b"raw"})
    zf = zipfile.ZipFile(io.BytesIO(zip_artifact(art)))
    assert set(zf.namelist()) == {"vic_sdk/__init__.py", "vic_sdk/client.py"}
    assert zf.read("vic_sdk/__init__.py") == b"x = 1\n"
    assert zf.read("vic_sdk/client.py") == b"raw"
