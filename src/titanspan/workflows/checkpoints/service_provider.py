"""Register native LangGraph checkpoints on a dedicated Redis instance.

Validate server identity before any workflow can write checkpoint state.
"""

from collections.abc import AsyncIterator
from typing import cast

from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from pydantic import RedisDsn
from redis.asyncio import Redis

from titanspan.container import Provider, Scope, provide


async def _server_id(client: Redis) -> str:
    """Read the Redis process identifier independently of its URL.

    Args:
        client: Open Redis client.

    Returns:
        The process identifier from INFO server.

    Raises:
        RuntimeError: If Redis does not report its process identifier.
    """
    # redis-py shares one response type between sync and async clients.
    info = await client.info(  # pyright: ignore[reportUnknownMemberType]
        "server",
    )
    run_id = cast("dict[str, object]", info).get("run_id")
    if not isinstance(run_id, str) or not run_id:
        message = "Redis INFO server must report a run_id."
        raise RuntimeError(message)
    return run_id


class CheckpointProvider(Provider):
    """Provide the native Redis saver in application scope.

    Applications supply a dedicated standalone Redis connection. Both
    connections must permit INFO server to check isolation.
    """

    def __init__(self, checkpoint_url: RedisDsn) -> None:
        """Record the validated connection URL for checkpoints.

        Args:
            checkpoint_url: URL for the dedicated checkpoint Redis instance.
        """
        super().__init__()
        self._checkpoint_url = str(checkpoint_url)

    @provide(scope=Scope.APP)
    async def checkpoint_saver(
        self,
        cache: Redis,
    ) -> AsyncIterator[AsyncRedisSaver]:
        """Open the saver after confirming the Redis instances are separate.

        Args:
            cache: The application cache Redis client.

        Yields:
            The native asynchronous LangGraph checkpoint saver.

        Raises:
            ValueError: If checkpoint and cache connections share Redis.
        """
        # redis-py leaves optional URL keyword arguments untyped.
        redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
            self._checkpoint_url,
        )
        async with redis:
            if await _server_id(cache) == await _server_id(redis):
                message = "Workflow checkpoints require a separate Redis."
                raise ValueError(message)
            async with AsyncRedisSaver.from_conn_string(
                redis_client=redis,
            ) as saver:
                yield saver
