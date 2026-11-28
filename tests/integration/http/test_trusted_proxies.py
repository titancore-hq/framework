"""Verify forwarded request metadata respects explicit proxy trust.

The tests use a real Starlette ASGI stack and the native request contract.
"""

from http import HTTPStatus
from typing import Annotated

import pytest
from fastapi import Depends
from fastapi import Request as FastAPIRequest
from fastapi.testclient import TestClient
from starlette.middleware import Middleware

from titanspan.contracts.http import HttpRequest
from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import TrustedHostMiddleware

pytestmark = pytest.mark.integration


def test_trusted_proxy_updates_request_metadata_and_host_policy() -> None:
    """Honor forwarded values only from the configured proxy chain.

    Host policy validates the effective host after trusted proxy processing.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "trusted proxy"},
                "http": {
                    "server": {
                        "trusted_proxies": [
                            "127.0.0.1",
                            "10.0.0.0/8",
                        ],
                    }
                },
            }
        )
        .with_asgi_middleware(
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=["public.example"],
            )
        )
        .build()
    )
    resolve_request = application.dependency(HttpRequest)

    async def endpoint(
        backend: FastAPIRequest,
        request: Annotated[HttpRequest, Depends(resolve_request)],
    ) -> dict[str, str | None]:
        """Expose effective request values for behavioral assertions.

        The response contains metadata only, not forwarded header contents.
        """
        client = backend.client
        return {
            "client": None if client is None else client.host,
            "host": request.host,
            "scheme": request.scheme,
            "root_path": backend.scope["root_path"],
            "url": backend.url.netloc + backend.url.path,
        }

    application.asgi.add_api_route("/details", endpoint)

    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={
                "Host": "internal.example",
                "X-Forwarded-For": "203.0.113.10, 10.0.0.8",
                "X-Forwarded-Host": "public.example",
                "X-Forwarded-Port": "8443",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Prefix": "/edge",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "client": "203.0.113.10",
        "host": "public.example",
        "scheme": "https",
        "root_path": "/edge",
        "url": "public.example:8443/details",
    }


def test_untrusted_peer_cannot_override_forwarded_request_metadata() -> None:
    """Ignore spoofed forwarding headers from an untrusted direct peer.

    The original peer and Host header remain visible to the native request.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "untrusted proxy"},
                "http": {"server": {"trusted_proxies": ["127.0.0.1"]}},
            }
        )
        .build()
    )
    resolve_request = application.dependency(HttpRequest)

    async def endpoint(
        backend: FastAPIRequest,
        request: Annotated[HttpRequest, Depends(resolve_request)],
    ) -> dict[str, str | None]:
        """Expose original metadata when the peer is not trusted.

        The response excludes the untrusted forwarding header values.
        """
        client = backend.client
        return {
            "client": None if client is None else client.host,
            "host": request.host,
            "scheme": request.scheme,
        }

    application.asgi.add_api_route("/details", endpoint)

    with TestClient(
        application.asgi,
        client=("192.0.2.20", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={
                "Host": "internal.example",
                "X-Forwarded-For": "203.0.113.10",
                "X-Forwarded-Host": "attacker.example",
                "X-Forwarded-Proto": "https",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "client": "192.0.2.20",
        "host": "internal.example",
        "scheme": "http",
    }


def test_trusted_proxy_header_allowlist_is_enforced() -> None:
    """Ignore trusted proxy fields excluded by application configuration.

    The client address can be trusted while the host and scheme remain local.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "trusted proxy header allowlist"},
                "http": {
                    "server": {
                        "trusted_proxies": ["127.0.0.1"],
                        "trusted_proxy_headers": ["x-forwarded-for"],
                    }
                },
            }
        )
        .build()
    )
    resolve_request = application.dependency(HttpRequest)

    async def endpoint(
        backend: FastAPIRequest,
        request: Annotated[HttpRequest, Depends(resolve_request)],
    ) -> dict[str, str | None]:
        """Return effective client, host, and scheme values.

        Forwarded values are excluded from the response body.
        """
        client = backend.client
        return {
            "client": None if client is None else client.host,
            "host": request.host,
            "scheme": request.scheme,
        }

    application.asgi.add_api_route("/details", endpoint)

    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={
                "Host": "internal.example",
                "X-Forwarded-For": "203.0.113.10",
                "X-Forwarded-Host": "attacker.example",
                "X-Forwarded-Proto": "https",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "client": "203.0.113.10",
        "host": "internal.example",
        "scheme": "http",
    }


def test_malformed_forwarded_host_is_ignored() -> None:
    """Ignore malformed authorities supplied by an otherwise trusted peer.

    Invalid forwarded syntax must not escape the request boundary as an error.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "malformed forwarded host"},
                "http": {"server": {"trusted_proxies": ["127.0.0.1"]}},
            }
        )
        .build()
    )
    resolve_request = application.dependency(HttpRequest)

    async def endpoint(
        request: Annotated[HttpRequest, Depends(resolve_request)],
    ) -> dict[str, str]:
        """Return the host retained after malformed metadata is ignored.

        Forwarded header contents are omitted from the response.
        """
        return {"host": request.host}

    application.asgi.add_api_route("/details", endpoint)

    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={
                "Host": "internal.example",
                "X-Forwarded-Host": "[::1",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {"host": "internal.example"}
