"""Expose direct HTTP convenience methods on a scoped client.

HTTPX owns request handling, options, and network behavior.
"""

from httpx import URL, AsyncClient, Response


class Http:
    """Provide an expressive entry point to the shared HTTP client.

    Dishka can inject this facade alongside the native client.
    """

    def __init__(self, client: AsyncClient) -> None:
        """Bind the facade to a client owned by the application.

        Args:
            client: Application-scoped HTTPX client.
        """
        self.client = client

    async def get(self, url: str | URL) -> Response:
        """Send a GET request with the application's client.

        Args:
            url: Destination URL.

        Returns:
            The native HTTPX response.
        """
        return await self.client.get(url)
