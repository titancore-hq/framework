"""Own native stream iterators across receiver shutdown.

Redis Streams mechanics remain entirely inside the delegated broker.
"""

from collections.abc import AsyncGenerator

from taskiq import AckableMessage
from taskiq_redis import RedisStreamBroker as BaseRedisStreamBroker


class Broker(BaseRedisStreamBroker):
    """Retain the native iterator so graceful shutdown releases claim locks.

    The native claim lease limits how long a crashed worker can block claims.
    """

    _listener: AsyncGenerator[AckableMessage, None] | None = None

    def listen(self) -> AsyncGenerator[AckableMessage, None]:
        """Return the native iterator with explicit adapter ownership.

        Returns:
            Native acknowledged Redis stream deliveries.
        """
        self._listener = super().listen()
        return self._listener

    async def close_listener(self) -> None:
        """Close the suspended native iterator before releasing broker pools.

        Claim locks and Redis connections remain native context managers.
        """
        if self._listener is not None:
            await self._listener.aclose()
            self._listener = None


__all__: list[str] = []
