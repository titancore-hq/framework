"""Verify shared HTTPX client ownership.

Dishka creates and closes the native client.
"""

from http import HTTPStatus

import pytest
from httpx import URL, AsyncClient, Response

from titanspan import Application
from titanspan.facades import Http
from titanspan.http.client import HttpClientProvider


@pytest.mark.integration
@pytest.mark.anyio
async def test_http_client_provider_shares_and_closes_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Share one native HTTPX client for the application lifetime.

    Verify that shutdown closes the client and its connection pool.
    """
    async with Application(providers=(HttpClientProvider(),)) as application:
        client = await application.services.get(AsyncClient)
        assert client is await application.services.get(AsyncClient)
        assert not client.is_closed
        http = await application.services.get(Http)
        assert http.client is client

        async def fake_get(url: str | URL) -> Response:
            """Return a response without contacting the network.

            Record the URL received from the facade.
            """
            assert url == "https://example.com/"
            return Response(HTTPStatus.OK)

        monkeypatch.setattr(client, "get", fake_get)
        assert (
            await http.get("https://example.com/")
        ).status_code == HTTPStatus.OK

    assert client.is_closed
