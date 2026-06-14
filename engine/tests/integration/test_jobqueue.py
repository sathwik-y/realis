import pytest
from testcontainers.redis import RedisContainer

from vic.adapters.jobqueue.redis_streams import RedisStreamsJobQueue


@pytest.fixture(scope="module")
def redis_url():
    with RedisContainer("redis:7-alpine") as rc:
        host = rc.get_container_host_ip()
        port = rc.get_exposed_port(6379)
        yield f"redis://{host}:{port}/0"


async def test_publish_consume_ack(redis_url):
    q = RedisStreamsJobQueue(redis_url, "vic:jobs:test", "engine", "c1")
    await q.ensure()
    await q.publish(
        {
            "type": "PING",
            "version": 1,
            "payload": {"nonce": "n1"},
            "enqueued_at": "2026-06-14T00:00:00Z",
        }
    )
    messages = await q.consume(block_ms=3000)
    assert len(messages) == 1
    assert messages[0].body["type"] == "PING"
    assert messages[0].body["payload"]["nonce"] == "n1"
    await q.ack(messages[0].id)
    await q.close()


async def test_ensure_is_idempotent(redis_url):
    q = RedisStreamsJobQueue(redis_url, "vic:jobs:test2", "engine", "c1")
    await q.ensure()
    await q.ensure()  # must not raise on BUSYGROUP
    await q.close()
