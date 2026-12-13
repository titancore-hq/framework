"""Provide framework request adapters in the active request scope.

The container releases multipart resources after the ASGI response completes.
"""

from __future__ import annotations

# The delegated factory resolver evaluates these annotations.
from collections.abc import AsyncIterator  # noqa: TC003

from titancore.container import Provider, Scope, provide
from titancore.contracts.container import Container  # noqa: TC001
from titancore.contracts.filesystem import FilesystemManager
from titancore.contracts.http import Request as RequestContract
from titancore.http.context import current_request
from titancore.http.request import Request


class HttpServiceProvider(Provider):
    """Resolve one framework request per HTTP request.

    The HTTP kernel registers this integration automatically.
    """

    def __init__(self) -> None:
        """Expose the request through its public contract.

        The request contract alias resolves through the container graph.
        """
        super().__init__()
        self.alias_service(Request, RequestContract)

    @provide(scope=Scope.REQUEST)
    async def provide_request(
        self, container: Container
    ) -> AsyncIterator[Request]:
        """Adapt the route request while preserving its parsing cache.

        Args:
            container: Canonical resolver used only when an upload is
                explicitly stored.

        Yields:
            Framework request adapter.
        """

        async def filesystem() -> FilesystemManager:
            """Resolve storage only when an upload is explicitly stored.

            Returns:
                Application-owned filesystem manager.
            """
            return await container.get(FilesystemManager)

        adapter = Request(current_request(), filesystem)
        try:
            yield adapter
        finally:
            await adapter.close()


__all__ = ["HttpServiceProvider"]
