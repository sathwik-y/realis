"""A blocking XREADGROUP that elapses with no new entries must read as "no messages".

redis-py 8 enforces a ~5s read ceiling, so the worker's idle poll (block=5000ms, the
configured poll_block_ms) raises redis TimeoutError instead of returning nil over the
real container->redis path. The adapter has to translate that into [] to honor the
JobQueue "empty list on timeout" contract -- otherwise the worker treats every idle
poll as a failure and spins on "consume failed; backing off".
"""

from redis.exceptions import TimeoutError as RedisTimeoutError

from vic.adapters.jobqueue.redis_streams import RedisStreamsJobQueue


class _TimingOutRedis:
    async def xreadgroup(self, *args, **kwargs):
        raise RedisTimeoutError("Timeout reading from redis:6379")


async def test_consume_translates_blocking_timeout_to_empty_list():
    q = RedisStreamsJobQueue("redis://unused:6379/0", "vic:jobs", "engine", "c1")
    q._r = _TimingOutRedis()  # type: ignore[assignment]
    assert await q.consume(block_ms=5000) == []
