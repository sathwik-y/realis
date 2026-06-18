"""Presigned download URLs must be reachable by the browser. Locally the engine talks to MinIO
over the internal docker host (minio:9000) for put/get, but a presigned URL handed to the browser
has to use the externally reachable host (localhost:9000) — the signature covers the host, so it
can't be rewritten after signing. Presigning is offline, so this stays a fast unit test.
"""

from vic.adapters.blobstore.s3 import S3BlobStore


def _store(**kw):
    return S3BlobStore(
        endpoint="http://minio:9000",
        region="us-east-1",
        access_key="minioadmin",
        secret_key="minioadmin",
        bucket="vic-artifacts",
        **kw,
    )


def test_presign_uses_public_endpoint_when_set():
    url = _store(public_endpoint="http://localhost:9000").presign_get(
        "artifacts/r/python_sdk.zip", 60
    )
    assert url.startswith("http://localhost:9000/")
    assert "minio:9000" not in url


def test_presign_defaults_to_internal_endpoint():
    url = _store().presign_get("artifacts/r/python_sdk.zip", 60)
    assert url.startswith("http://minio:9000/")


def test_presign_sets_attachment_filename_from_key():
    # So the proxied download saves as python_sdk.zip, not the route's last segment ("download").
    from urllib.parse import unquote

    url = _store().presign_get("artifacts/r/python_sdk.zip", 60)
    assert "response-content-disposition" in url.lower()
    assert 'attachment; filename="python_sdk.zip"' in unquote(url)
