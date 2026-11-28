"""Verify forwarded request metadata respects explicit proxy trust.

The tests use a real Starlette ASGI stack and the native request contract.
"""

from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, cast

import anyio
import httpx2
import pytest
from fastapi import Depends
from fastapi import Request as FastAPIRequest
from fastapi.testclient import TestClient
from starlette.middleware import Middleware
from uvicorn.middleware.proxy_headers import (
    ProxyHeadersMiddleware as UvicornProxyHeadersMiddleware,
)

from titanspan.contracts.http import HttpRequest
from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import TrustedHostMiddleware

pytestmark = pytest.mark.integration

if TYPE_CHECKING:
    from starlette.types import ASGIApp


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
            "url_for": str(backend.url_for("endpoint")),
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
                "X-Forwarded-Prefix": "/edge%20public",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "client": "203.0.113.10",
        "host": "public.example",
        "scheme": "https",
        "root_path": "/edge%20public",
        "url": "public.example:8443/details",
        "url_for": "https://public.example:8443/edge%20public/details",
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


def test_conflicting_forwarded_headers_use_the_nearest_values() -> None:
    """Use the last trusted proxy values and generate its public route URL.

    Duplicate fields model a chain where each proxy appends its own value.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "conflicting forwarded headers"},
                "http": {"server": {"trusted_proxies": ["127.0.0.1"]}},
            }
        )
        .build()
    )
    resolve_request = application.dependency(HttpRequest)

    async def endpoint(
        backend: FastAPIRequest,
        request: Annotated[HttpRequest, Depends(resolve_request)],
    ) -> dict[str, str]:
        """Expose validated metadata and its generated public URL.

        Args:
            backend: FastAPI request used for route-aware URL generation.
            request: Native request with proxy policy already applied.
        """
        return {
            "host": request.host,
            "scheme": request.scheme,
            "url": str(backend.url_for("endpoint")),
        }

    application.asgi.add_api_route("/details", endpoint)
    headers = [
        ("Host", "internal.example"),
        ("X-Forwarded-For", "203.0.113.10, 10.0.0.8"),
        ("X-Forwarded-Host", "spoofed.example"),
        ("X-Forwarded-Host", "public.example"),
        ("X-Forwarded-Port", "8080"),
        ("X-Forwarded-Port", "9443"),
        ("X-Forwarded-Proto", "http"),
        ("X-Forwarded-Proto", "https"),
        ("X-Forwarded-Prefix", "/internal"),
        ("X-Forwarded-Prefix", "/edge%20public"),
    ]
    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get("/details", headers=headers)

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "host": "public.example",
        "scheme": "https",
        "url": "https://public.example:9443/edge%20public/details",
    }


def test_forwarded_client_walks_trusted_hops_from_the_direct_peer() -> None:
    """Stop at the nearest untrusted proxy and ignore older client claims.

    Only addresses to the right of the first untrusted hop can influence the
    selected client address.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "multi-hop proxy chain"},
                "http": {
                    "server": {
                        "trusted_proxies": ["127.0.0.1", "10.0.0.0/8"],
                    }
                },
            }
        )
        .build()
    )

    async def endpoint(backend: FastAPIRequest) -> dict[str, str | None]:
        """Expose the client selected after trusted-chain processing.

        The endpoint does not include the untrusted older chain values.
        """
        client = backend.client
        address = None if client is None else client.host
        return {"client": address}

    application.asgi.add_api_route("/client", endpoint)
    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/client",
            headers={
                "X-Forwarded-For": ("203.0.113.10, 198.51.100.9, 10.0.0.8"),
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {"client": "198.51.100.9"}


@pytest.mark.parametrize(
    "prefix",
    [
        "/%2e%2e/private",
        "/edge%2F..%2Fprivate",
        "/edge%ZZ",
        "/edge%FF",
        "/edge%",
    ],
)
def test_unsafe_encoded_forwarded_prefix_is_ignored(prefix: str) -> None:
    """Ignore encoded traversal and malformed escapes in trusted prefixes.

    Safe encoded path characters are covered by URL generation integration.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "unsafe encoded prefix"},
                "http": {"server": {"trusted_proxies": ["127.0.0.1"]}},
            }
        )
        .build()
    )

    async def endpoint(backend: FastAPIRequest) -> dict[str, str]:
        """Return the effective root and generated URL path.

        Args:
            backend: ASGI request used for route URL generation.
        """
        return {
            "root_path": backend.scope["root_path"],
            "url": str(backend.url_for("endpoint")),
        }

    application.asgi.add_api_route("/details", endpoint)
    with TestClient(
        application.asgi,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={"X-Forwarded-Prefix": prefix},
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "root_path": "",
        "url": "http://testserver/details",
    }


def test_uvicorn_proxy_processing_is_not_reinterpreted_by_http() -> None:
    """Respect Uvicorn's proxy normalization without processing it twice.

    Uvicorn owns client and scheme fields when its proxy middleware is enabled;
    Titanspan ignores forwarded host and prefix data after the peer changes.
    """
    application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "uvicorn proxy boundary"},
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
        """Expose metadata after Uvicorn and application middleware run.

        Forwarded header text is omitted from the endpoint response.
        """
        client = backend.client
        return {
            "client": None if client is None else client.host,
            "host": request.host,
            "scheme": request.scheme,
            "url": str(backend.url_for("endpoint")),
        }

    application.asgi.add_api_route("/details", endpoint)
    # Uvicorn and Starlette type ASGI scopes differently, though both accept
    # the same runtime ASGI 3 call shape at this upstream adapter boundary.
    uvicorn_application: ASGIApp = cast(
        "ASGIApp",
        UvicornProxyHeadersMiddleware(
            cast("Any", application.asgi),
            trusted_hosts=["127.0.0.1", "10.0.0.0/8"],
        ),
    )
    with TestClient(
        uvicorn_application,
        client=("127.0.0.1", 8080),
    ) as client:
        result = client.get(
            "/details",
            headers={
                "Host": "internal.example",
                "X-Forwarded-For": "203.0.113.10, 10.0.0.8",
                "X-Forwarded-Host": "public.example",
                "X-Forwarded-Prefix": "/edge",
                "X-Forwarded-Proto": "https",
            },
        )

    assert result.status_code == HTTPStatus.OK
    assert result.json() == {
        "client": "203.0.113.10",
        "host": "internal.example",
        "scheme": "https",
        "url": "https://internal.example/details",
    }


@pytest.mark.anyio
async def test_concurrent_proxy_config_is_application_local() -> None:
    """Apply each application's proxy allowlist to its own concurrent request.

    Both applications receive the same peer and forwarding header values.
    """
    trusted_application = (
        ApplicationBuilder(Application)
        .with_config(
            {
                "app": {"name": "trusted concurrent app"},
                "http": {"server": {"trusted_proxies": ["127.0.0.1"]}},
            }
        )
        .build()
    )
    untrusted_application = (
        ApplicationBuilder(Application)
        .with_config({"app": {"name": "untrusted concurrent app"}})
        .build()
    )
    trusted_request = trusted_application.dependency(HttpRequest)
    untrusted_request = untrusted_application.dependency(HttpRequest)

    async def trusted_endpoint(
        request: Annotated[HttpRequest, Depends(trusted_request)],
    ) -> dict[str, str]:
        """Expose the trusted application's effective host.

        Forwarded data appears only as the parsed host result.
        """
        return {"host": request.host}

    async def untrusted_endpoint(
        request: Annotated[HttpRequest, Depends(untrusted_request)],
    ) -> dict[str, str]:
        """Expose the untrusted application's effective host.

        Forwarded data appears only as the parsed host result.
        """
        return {"host": request.host}

    trusted_application.asgi.add_api_route("/host", trusted_endpoint)
    untrusted_application.asgi.add_api_route("/host", untrusted_endpoint)
    results: dict[str, str] = {}

    async def fetch_host(
        name: str,
        client: httpx2.AsyncClient,
    ) -> None:
        """Record one concurrent response under its application label.

        Args:
            name: Key identifying the application under test.
            client: ASGI transport client for that application.
        """
        response = await client.get(
            "/host",
            headers={
                "Host": "internal.example",
                "X-Forwarded-Host": "public.example",
            },
        )
        assert response.status_code == HTTPStatus.OK
        results[name] = response.json()["host"]

    trusted_transport = httpx2.ASGITransport(
        app=trusted_application.asgi,
        client=("127.0.0.1", 8080),
    )
    untrusted_transport = httpx2.ASGITransport(
        app=untrusted_application.asgi,
        client=("127.0.0.1", 8080),
    )

    async with (
        trusted_application.asgi.router.lifespan_context(
            trusted_application.asgi
        ),
        untrusted_application.asgi.router.lifespan_context(
            untrusted_application.asgi
        ),
        httpx2.AsyncClient(
            transport=trusted_transport,
            base_url="http://internal.example",
        ) as trusted_client,
        httpx2.AsyncClient(
            transport=untrusted_transport,
            base_url="http://internal.example",
        ) as untrusted_client,
        anyio.create_task_group() as tasks,
    ):
        tasks.start_soon(fetch_host, "trusted", trusted_client)
        tasks.start_soon(fetch_host, "untrusted", untrusted_client)

    assert results == {
        "trusted": "public.example",
        "untrusted": "internal.example",
    }
