"""Job queue interface. Local impl = Redis Streams (consumer groups + acks); prod = SQS."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Message:
    id: str          # queue message id (used to ack)
    body: dict       # the decoded job envelope


class JobQueue(ABC):
    @abstractmethod
    async def ensure(self) -> None:
        """Create the stream/consumer-group if absent. Idempotent."""

    @abstractmethod
    async def publish(self, job: dict) -> str: ...

    @abstractmethod
    async def consume(self, block_ms: int, count: int = 10) -> list[Message]:
        """Read up to `count` new messages, blocking up to `block_ms`. Empty list on timeout."""

    @abstractmethod
    async def ack(self, message_id: str) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...
