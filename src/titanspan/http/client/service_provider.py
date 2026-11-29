"""Provide a shared HTTPX client through Dishka.

The application container closes the client and its connection pool.
"""

from collections.abc import AsyncIterator

from httpx import AsyncClient

from titanspan.container import Provider, Scope, provide
from titanspan.facades import Http


class HttpClientProvider(Provider):
    """Register an application-scoped HTTPX client.

    The container creates the client when a service first requests it.
    """

    @provide(scope=Scope.APP)
    async def http_client(self) -> AsyncIterator[AsyncClient]:
        """Open a client for the application lifetime.

        Yields:
            The native HTTPX client.
        """
        async with AsyncClient() as client:
            yield client

    @provide(scope=Scope.APP)
    def http_facade(self, client: AsyncClient) -> Http:
        """Expose the scoped HTTP facade.

        Args:
            client: Application-owned HTTPX client.

        Returns:
            A facade that delegates to the client.
        """
        return Http(client)


__all__ = ["HttpClientProvider"]
