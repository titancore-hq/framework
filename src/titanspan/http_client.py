"""Provide a shared HTTPX client through Dishka.

The application container closes the client and its connection pool.
"""

from collections.abc import AsyncIterator

from httpx import AsyncClient

from titanspan.dependencies import Provider, Scope, provide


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


__all__ = ["HttpClientProvider"]
