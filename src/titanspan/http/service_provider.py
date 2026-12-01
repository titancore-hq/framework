"""Provide framework request adapters in the active request scope.

The container releases multipart resources after the ASGI response completes.
"""

from collections.abc import AsyncIterator

from titanspan.container import Provider, Scope, provide
from titanspan.contracts.container import Container
from titanspan.contracts.filesystem import FilesystemManager
from titanspan.contracts.http import Request as RequestContract
from titanspan.http.context import current_request
from titanspan.http.request import Request


class HttpServiceProvider(Provider):
    """Resolve one framework request per HTTP request.

    The HTTP kernel registers this integration automatically.
    """

    def __init__(self, application: Container) -> None:
        """Expose the request through its public contract.

        Args:
            application: Container used for optional storage resolution.
        """
        super().__init__()
        self._application = application
        self.alias_service(Request, RequestContract)

    @provide(scope=Scope.REQUEST)
    async def provide_request(self) -> AsyncIterator[Request]:
        """Adapt the route request while preserving its parsing cache.

        Yields:
            Framework request adapter.
        """
        adapter = Request(current_request(), self._filesystem)
        try:
            yield adapter
        finally:
            await adapter.close()

    async def _filesystem(self) -> FilesystemManager:
        """Resolve storage only when an upload is explicitly stored.

        Returns:
            Application-owned filesystem manager.
        """
        return await self._application.get(FilesystemManager)


__all__ = ["HttpServiceProvider"]
