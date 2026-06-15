import pathlib

import pytest
from sqlalchemy import create_engine
from testcontainers.core.container import DockerContainer
from testcontainers.core.waiting_utils import wait_for_logs
from testcontainers.postgres import PostgresContainer

from vic.adapters.blobstore.s3 import S3BlobStore

V1_SQL = (
    pathlib.Path(__file__).parents[3] / "app-api/src/main/resources/db/migration/V1__init.sql"
)


def _statements(sql: str) -> list[str]:
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


@pytest.fixture(scope="module")
def pg_url():
    """A pgvector Postgres with the canonical V1 schema applied; yields its asyncpg URL."""
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as pg:
        sync_engine = create_engine(pg.get_connection_url())
        with sync_engine.begin() as conn:
            for stmt in _statements(V1_SQL.read_text()):
                conn.exec_driver_sql(stmt)
        sync_engine.dispose()
        host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
        yield f"postgresql+asyncpg://{pg.username}:{pg.password}@{host}:{port}/{pg.dbname}"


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
