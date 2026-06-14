import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.waiting_utils import wait_for_logs

from vic.adapters.blobstore.s3 import S3BlobStore


@pytest.fixture(scope="session")
def blobstore():
    """One MinIO container shared by all integration tests that need a blob store."""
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
