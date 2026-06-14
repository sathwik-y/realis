from ...config import Settings, get_settings
from .base import JobQueue, Message
from .redis_streams import RedisStreamsJobQueue


def get_jobqueue(settings: Settings | None = None) -> JobQueue:
    s = settings or get_settings()
    return RedisStreamsJobQueue(
        url=s.redis_url,
        stream=s.queue_stream,
        group=s.queue_group,
        consumer=s.queue_consumer,
    )


__all__ = ["JobQueue", "Message", "RedisStreamsJobQueue", "get_jobqueue"]
