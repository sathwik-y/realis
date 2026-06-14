import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.waiting_utils import wait_for_logs

from vic.adapters.blobstore.s3 import S3BlobStore


@pytest.fixture(scope="module")
def blobstore():
    container = (
        DockerContainer("minio/minio:latest")
        .with_env("MINIO_ROOT_USER", "minioadmin")
        .with_env("MINIO_ROOT_PASSWORD", "minioadmin")
        .with_command("server /data")
        .with_exposed_ports(9000)
    )
    container.start()
    try:
        wait_for_logs(container, "API:", timeout=30)
        host = container.get_container_host_ip()
        port = container.get_exposed_port(9000)
        bs = S3BlobStore(
            endpoint=f"http://{host}:{port}",
            region="us-east-1",
            access_key="minioadmin",
            secret_key="minioadmin",
            bucket="vic-test",
        )
        bs.ensure_bucket()
        yield bs
    finally:
        container.stop()


def test_put_get_exists_delete(blobstore):
    blobstore.put("docs/a/b.html", b"<html>hi</html>", "text/html")
    assert blobstore.exists("docs/a/b.html")
    assert blobstore.get("docs/a/b.html") == b"<html>hi</html>"
    blobstore.delete("docs/a/b.html")
    assert not blobstore.exists("docs/a/b.html")


def test_presign_returns_url(blobstore):
    blobstore.put("k.txt", b"x")
    url = blobstore.presign_get("k.txt", expires_s=120)
    assert url.startswith("http")
    assert "k.txt" in url


def test_missing_key_not_exists(blobstore):
    assert not blobstore.exists("nope/missing.bin")
