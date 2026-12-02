"""Compose shared AI resources from existing framework services.

Application-owned dependencies remain borrowed rather than recreated.
"""

from collections.abc import Awaitable, Callable, Mapping

from titancore.ai.checkpoints.redis import RedisCheckpointer
from titancore.ai.exceptions import CLOSED_MESSAGE, AIError
from titancore.ai.providers.factory import Factory as ModelFactory
from titancore.ai.tools.factory import Factory as ToolFactory
from titancore.cache.repository import Repository
from titancore.concurrency import ConcurrencyManager
from titancore.contracts.concurrency import (
    ConcurrencyManager as ConcurrencyManagerContract,
)
from titancore.contracts.container import Container
from titancore.contracts.logging import Logger as LoggerContract
from titancore.contracts.parallel import (
    ParallelManager as ParallelManagerContract,
)
from titancore.logging import Logger
from titancore.parallel import ParallelManager
from titancore.support import Env


class Resources:
    """Own AI adapters and borrow configured framework services.

    Standalone use owns only the default services it creates.
    """

    def __init__(
        self,
        configuration: Mapping[str, object] | None = None,
        *,
        cache: Repository | None = None,
        container: Container | None = None,
        concurrency: ConcurrencyManagerContract | None = None,
        parallel: ParallelManagerContract | None = None,
        logger: LoggerContract | None = None,
    ) -> None:
        """Compose reusable framework resources without connecting clients.

        Args:
            configuration: Application AI provider settings.
            cache: Existing cache repository for persistent checkpoints.
            container: Resolver for application tool constructors.
            concurrency: Existing concurrency service or a stateless default.
            parallel: Existing parallel service or a lazily owned default.
            logger: Application logger or a standalone AI channel.
        """
        environment = None
        if container is not None and container.bound(Env):
            selected = container.make(Env)
            if isinstance(selected, Env):
                environment = selected
        self.checkpoints = RedisCheckpointer(cache, configuration)
        self.models = ModelFactory(configuration, environment)
        self.concurrency = (
            concurrency if concurrency is not None else ConcurrencyManager()
        )
        self.parallel = parallel if parallel is not None else ParallelManager()
        self.logger = logger if logger is not None else Logger("ai")
        self.tools = ToolFactory(self.parallel, container)
        self._owns_parallel = parallel is None
        self._closed = False

    def ensure_open(self) -> None:
        """Reject new work after application resource cleanup.

        Retained agent and workflow adapters share this lifecycle boundary.
        """
        if self._closed:
            raise AIError(CLOSED_MESSAGE)

    async def close(self) -> None:
        """Release owned adapters while retaining borrowed services.

        Every owned resource gets a cleanup attempt before errors propagate.
        """
        if self._closed:
            return
        self._closed = True
        failures: list[Exception] = []
        cleanup: list[Callable[[], Awaitable[None]]] = [
            self.models.close,
            self.checkpoints.close,
        ]
        if self._owns_parallel:
            cleanup.append(self.parallel.close)
        for close in cleanup:
            try:
                await close()
            except Exception as error:
                failures.append(error)
        if failures:
            message = "AI cleanup failed."
            raise ExceptionGroup(message, failures)


__all__: list[str] = []
