"""Adapt ASGI middleware and enforce native trusted proxy policy.

Starlette owns CORS, Host validation, and HTTPS redirect mechanics.
"""

from __future__ import annotations

import ipaddress
from http import HTTPStatus
from typing import TYPE_CHECKING, TypedDict, Unpack, cast
from urllib.parse import unquote_to_bytes, urlsplit

from starlette.middleware.cors import CORSMiddleware as StarletteCorsMiddleware
from starlette.middleware.httpsredirect import (
    HTTPSRedirectMiddleware as StarletteHttpsRedirectMiddleware,
)
from starlette.middleware.trustedhost import (
    TrustedHostMiddleware as StarletteTrustedHostMiddleware,
)
from starlette.responses import JSONResponse as StarletteJSONResponse

_MIN_PORT = 1
_MAX_PORT = 65_535
_MAX_PORT_DIGITS = 5
_IPV6_VERSION = 6
_PRINTABLE_ASCII_MIN = 33
_PRINTABLE_ASCII_MAX = 126
_MALFORMED_PATH_DETAIL = "Malformed URL path."
_HEX_ESCAPE_LENGTH = 2
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")

if TYPE_CHECKING:
    from collections.abc import Sequence

    from starlette.types import ASGIApp, Message, Receive, Scope, Send


class CorsMiddleware:
    """Apply Starlette CORS handling to an ASGI application.

    Configure explicit origins and methods for browser-facing endpoints.
    """

    def __init__(self, app: ASGIApp, **options: Unpack[_CorsOptions]) -> None:
        """Build a CORS policy through Starlette's public middleware API.

        Args:
            app: Downstream ASGI application.
            options: Public Starlette CORS options for origins, methods,
                headers, credentials, exposed values, and preflight caching.
        """
        self._app = StarletteCorsMiddleware(app, **options)

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Delegate one ASGI message flow to Starlette's CORS middleware.

        Starlette retains ownership of preflight handling and response headers.
        """
        await self._app(scope, receive, send)

    _app: ASGIApp


class HttpsRedirectMiddleware:
    """Redirect HTTP and WS requests to their secure schemes.

    Starlette owns the ASGI redirect response and scheme handling.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap an ASGI application with Starlette's HTTPS redirect.

        Args:
            app: Downstream ASGI application.
        """
        self._app = StarletteHttpsRedirectMiddleware(app)

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Delegate redirect decisions to Starlette.

        The downstream app receives only secure HTTP or WebSocket requests.
        """
        await self._app(scope, receive, send)

    _app: ASGIApp


class TrustedHostMiddleware:
    """Reject requests whose Host header is outside an allowlist.

    The configured allowlist remains an application-owned security policy.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_hosts: Sequence[str],
        www_redirect: bool = False,
    ) -> None:
        """Wrap an application with Starlette Host validation.

        Args:
            app: Downstream ASGI application.
            allowed_hosts: Hostnames or wildcard suffixes accepted by policy.
            www_redirect: Whether to redirect allowed bare hosts to ``www``.
        """
        self._app = StarletteTrustedHostMiddleware(
            app,
            allowed_hosts=allowed_hosts,
            www_redirect=www_redirect,
        )

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Delegate Host validation and rejection responses to Starlette.

        The host allowlist remains the application security policy.
        """
        await self._app(scope, receive, send)

    _app: ASGIApp


class PathEncodingMiddleware:
    """Validate encoded paths and apply secure defaults at the ASGI edge.

    The path check runs before routing sees a lossy decoded path. The response
    wrapper covers backend middleware and response streams at this boundary.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        security_headers: Sequence[tuple[str, str]] = (),
    ) -> None:
        """Capture the downstream app and safe rejection headers.

        Args:
            app: Downstream ASGI application.
            security_headers: Validated response defaults for this app.
        """
        self._app = app
        self._security_headers = tuple(security_headers)

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Reject malformed encoded HTTP paths before route dispatch.

        Args:
            scope: ASGI connection metadata supplied by the server.
            receive: ASGI message receiver.
            send: ASGI message sender.
        """
        raw_path = scope.get("raw_path")
        if scope["type"] == "http" and isinstance(raw_path, bytes):
            try:
                unquote_to_bytes(raw_path).decode("utf-8")
            except UnicodeDecodeError:
                response = StarletteJSONResponse(
                    {"detail": _MALFORMED_PATH_DETAIL},
                    status_code=HTTPStatus.BAD_REQUEST,
                )
                for name, value in self._security_headers:
                    response.headers.setdefault(name, value)
                await response(scope, receive, send)
                return

        async def send_with_security_headers(message: Message) -> None:
            """Add missing defaults to each HTTP response start message.

            This outer boundary also sees responses created by ASGI middleware
            that short-circuits before native middleware can inspect them.
            """
            if message["type"] == "http.response.start":
                headers = message.get("headers", [])
                existing = {name.lower() for name, _ in headers}
                additions = [
                    (name.encode("ascii"), value.encode("latin-1"))
                    for name, value in self._security_headers
                    if name.casefold().encode("ascii") not in existing
                ]
                if additions:
                    message = {**message, "headers": [*headers, *additions]}
            await send(message)

        await self._app(scope, receive, send_with_security_headers)

    _app: ASGIApp
    _security_headers: tuple[tuple[str, str], ...]


class TrustedProxyMiddleware:
    """Apply forwarded metadata only when the direct peer is trusted.

    The default configuration trusts no proxy. Laravel-compatible forwarded
    fields are rewritten on a copied ASGI scope before request construction.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        trusted_proxies: Sequence[str],
        trusted_headers: Sequence[str],
    ) -> None:
        """Capture one application's validated proxy and header policy.

        Args:
            app: Downstream ASGI application.
            trusted_proxies: Canonical IP networks, or explicit ``*`` trust.
            trusted_headers: Forwarded fields permitted by configuration.
        """
        self._app = app
        self._trust_all = tuple(trusted_proxies) == ("*",)
        self._trusted_networks = tuple(
            ipaddress.ip_network(network, strict=False)
            for network in trusted_proxies
            if network != "*"
        )
        self._trusted_headers = frozenset(
            header.casefold() for header in trusted_headers
        )

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Rewrite proxy metadata after confirming the connecting peer.

        Args:
            scope: ASGI connection metadata supplied by the server.
            receive: ASGI message receiver.
            send: ASGI message sender.
        """
        if scope["type"] not in {"http", "websocket"}:
            await self._app(scope, receive, send)
            return
        client = scope.get("client")
        if client is None or not self._is_trusted(client[0]):
            await self._app(scope, receive, send)
            return

        updated = cast("Scope", dict(scope))
        self._update_client(updated)
        self._update_scheme(updated)
        self._update_host(updated)
        self._update_prefix(updated)
        await self._app(updated, receive, send)

    def _is_trusted(self, host: str) -> bool:
        """Return whether an address belongs to the configured proxy set.

        Args:
            host: Address reported by the direct ASGI peer.
        """
        if self._trust_all:
            return True
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return False
        return any(address in network for network in self._trusted_networks)

    def _update_client(self, scope: Scope) -> None:
        """Select the nearest untrusted address from the forwarded chain.

        Args:
            scope: Per-request ASGI scope copy to update.
        """
        if "x-forwarded-for" not in self._trusted_headers:
            return
        values = _forwarded_values(scope, b"x-forwarded-for")
        chain = tuple(
            item.strip() for value in values for item in value.split(",")
        )
        if not chain or any(not item for item in chain):
            return
        addresses: list[str] = []
        for item in reversed(chain):
            address = _forwarded_ip(item)
            if address is None:
                return
            addresses.append(address)
            if not self._is_trusted(address):
                scope["client"] = (address, 0)
                return
        scope["client"] = (addresses[-1], 0)

    def _update_scheme(self, scope: Scope) -> None:
        """Apply a valid forwarded protocol for HTTP or WebSocket requests.

        Args:
            scope: Per-request ASGI scope copy to update.
        """
        if "x-forwarded-proto" not in self._trusted_headers:
            return
        forwarded = _last_forwarded_value(scope, b"x-forwarded-proto")
        if forwarded is None:
            return
        scheme = forwarded.casefold()
        if scope["type"] == "websocket":
            scheme = {"http": "ws", "https": "wss"}.get(scheme, scheme)
            if scheme in {"ws", "wss"}:
                scope["scheme"] = scheme
            return
        if scheme in {"http", "https"}:
            scope["scheme"] = scheme

    def _update_host(self, scope: Scope) -> None:
        """Apply a validated forwarded host and port to request metadata.

        Args:
            scope: Per-request ASGI scope copy to update.
        """
        forwarded_port = None
        if "x-forwarded-port" in self._trusted_headers:
            value = _last_forwarded_value(scope, b"x-forwarded-port")
            forwarded_port = _forwarded_port(value)

        forwarded_host = None
        if "x-forwarded-host" in self._trusted_headers:
            value = _last_forwarded_value(scope, b"x-forwarded-host")
            forwarded_host = _authority(value)

        if forwarded_host is not None:
            host, embedded_port = forwarded_host
            port = forwarded_port or embedded_port
            _replace_host(scope, _format_authority(host, port))
            server_port = port or _server_port(scope)
            if server_port is not None:
                scope["server"] = (host, server_port)
            return

        if forwarded_port is None:
            return
        host_header = _host_header(scope)
        if host_header is None:
            server = scope.get("server")
            if server is not None:
                scope["server"] = (server[0], forwarded_port)
            return
        host, _ = host_header
        _replace_host(scope, _format_authority(host, forwarded_port))
        scope["server"] = (host, forwarded_port)

    def _update_prefix(self, scope: Scope) -> None:
        """Add a safe forwarded path prefix to the ASGI root path.

        Args:
            scope: Per-request ASGI scope copy to update.
        """
        if "x-forwarded-prefix" not in self._trusted_headers:
            return
        value = _last_forwarded_value(scope, b"x-forwarded-prefix")
        prefix = _safe_prefix(value)
        if prefix is None or prefix == "/":
            return
        current = scope.get("root_path", "").rstrip("/")
        scope["root_path"] = f"{current}{prefix.rstrip('/')}"

    _app: ASGIApp
    _trust_all: bool
    _trusted_networks: tuple[
        ipaddress.IPv4Network | ipaddress.IPv6Network,
        ...,
    ]
    _trusted_headers: frozenset[str]


def _forwarded_values(scope: Scope, header_name: bytes) -> tuple[str, ...]:
    """Read ASCII values for one forwarded field in wire order.

    Args:
        scope: ASGI request metadata.
        header_name: Lowercase field name in the ASGI header list.

    Returns:
        Decoded values, or an empty tuple for malformed non-ASCII values.
    """
    headers = cast("Sequence[tuple[bytes, bytes]]", scope.get("headers", ()))
    values: list[str] = []
    for name, value in headers:
        if name.lower() != header_name:
            continue
        try:
            values.append(value.decode("ascii"))
        except UnicodeDecodeError:
            return ()
    return tuple(values)


def _last_forwarded_value(scope: Scope, header_name: bytes) -> str | None:
    """Return the nearest proxy's last comma-separated field value.

    Args:
        scope: ASGI request metadata.
        header_name: Lowercase field name in the ASGI header list.
    """
    values = _forwarded_values(scope, header_name)
    if not values:
        return None
    return values[-1].split(",")[-1].strip()


def _forwarded_ip(value: str) -> str | None:
    """Parse a forwarded IP literal with an optional numeric port.

    Args:
        value: One forwarded address token.

    Returns:
        A canonical IP literal, or ``None`` for malformed input.
    """
    candidate = value.strip()
    if candidate.startswith("["):
        boundary = candidate.find("]")
        if boundary < 0:
            return None
        address_text = candidate[1:boundary]
        suffix = candidate[boundary + 1 :]
        if suffix and (
            not suffix.startswith(":") or _forwarded_port(suffix[1:]) is None
        ):
            return None
    elif candidate.count(":") == 1:
        address_text, port_text = candidate.rsplit(":", 1)
        if _forwarded_port(port_text) is None:
            return None
    else:
        address_text = candidate
    try:
        return str(ipaddress.ip_address(address_text))
    except ValueError:
        return None


def _forwarded_port(value: str | None) -> int | None:
    """Parse one forwarded port within the TCP and UDP port range.

    Args:
        value: Candidate ASCII decimal port.
    """
    if (
        value is None
        or not value
        or len(value) > _MAX_PORT_DIGITS
        or not value.isascii()
        or not value.isdecimal()
    ):
        return None
    port = int(value)
    return port if _MIN_PORT <= port <= _MAX_PORT else None


def _authority(value: str | None) -> tuple[str, int | None] | None:
    """Validate a forwarded host authority without user info or paths.

    Args:
        value: Candidate host header value.

    Returns:
        A lowercase host and optional port, or ``None`` when invalid.
    """
    if value is None or not value or value != value.strip():
        return None
    if not _is_printable_ascii(value):
        return None
    if any(char in value for char in "/\\?#@,%"):
        return None
    try:
        parsed = urlsplit(f"//{value}")
        port = parsed.port
        host = parsed.hostname
    except ValueError:
        return None
    if (
        parsed.netloc != value
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
        or host is None
    ):
        return None
    host = host.casefold()
    if port is not None and not _MIN_PORT <= port <= _MAX_PORT:
        return None
    if not _is_valid_authority_host(host):
        return None
    return host, port


def _is_printable_ascii(value: str) -> bool:
    """Return whether a host authority contains printable ASCII only.

    Args:
        value: Candidate forwarded host authority.
    """
    return all(
        _PRINTABLE_ASCII_MIN <= ord(char) <= _PRINTABLE_ASCII_MAX
        for char in value
    )


def _is_valid_authority_host(host: str) -> bool:
    """Validate the hostname or address component of an authority.

    Args:
        host: Parsed hostname without brackets or port.
    """
    if ":" in host:
        try:
            return ipaddress.ip_address(host).version == _IPV6_VERSION
        except ValueError:
            return False
    return all(
        char.isascii() and (char.isalnum() or char in ".-") for char in host
    )


def _host_header(scope: Scope) -> tuple[str, int | None] | None:
    """Parse the current Host header using the forwarded-host rules.

    Args:
        scope: ASGI request metadata.
    """
    values = _forwarded_values(scope, b"host")
    return _authority(values[0]) if values else None


def _format_authority(host: str, port: int | None) -> str:
    """Format a validated host and optional port for an ASGI header.

    Args:
        host: Validated DNS name or IP literal.
        port: Optional validated TCP port.
    """
    authority_host = f"[{host}]" if ":" in host else host
    return authority_host if port is None else f"{authority_host}:{port}"


def _replace_host(scope: Scope, authority: str) -> None:
    """Replace duplicate Host fields with one validated authority.

    Args:
        scope: Per-request ASGI scope copy to update.
        authority: Validated ASCII host authority.
    """
    headers = cast("Sequence[tuple[bytes, bytes]]", scope.get("headers", ()))
    replacement: list[tuple[bytes, bytes]] = []
    inserted = False
    for name, value in headers:
        if name.lower() == b"host":
            if not inserted:
                replacement.append((b"host", authority.encode("ascii")))
                inserted = True
        else:
            replacement.append((name, value))
    if not inserted:
        replacement.append((b"host", authority.encode("ascii")))
    scope["headers"] = replacement


def _server_port(scope: Scope) -> int | None:
    """Return the existing ASGI server port when available.

    Args:
        scope: ASGI request metadata.
    """
    server = scope.get("server")
    return None if server is None else server[1]


def _safe_prefix(value: str | None) -> str | None:
    """Validate a forwarded root prefix before exposing it to URL handling.

    Args:
        value: Candidate absolute URL path prefix.
    """
    if value is None or not value.startswith("/"):
        return None
    if not _is_printable_ascii(value) or any(char in value for char in "\\?#"):
        return None
    if not _has_valid_percent_escapes(value):
        return None
    try:
        decoded = unquote_to_bytes(value).decode("utf-8")
    except UnicodeDecodeError:
        return None
    if (
        not decoded.isprintable()
        or "\\" in decoded
        or decoded.startswith("//")
        or any(segment in {".", ".."} for segment in decoded.split("/"))
    ):
        return None
    return value


def _has_valid_percent_escapes(value: str) -> bool:
    """Require each percent sign to begin one complete hexadecimal escape.

    Args:
        value: ASCII forwarded path prefix.
    """
    position = 0
    while position < len(value):
        if value[position] != "%":
            position += 1
            continue
        digits = value[position + 1 : position + 1 + _HEX_ESCAPE_LENGTH]
        if len(digits) != _HEX_ESCAPE_LENGTH or any(
            digit not in _HEX_DIGITS for digit in digits
        ):
            return False
        position += 1 + _HEX_ESCAPE_LENGTH
    return True


class _CorsOptions(TypedDict, total=False):
    """Type Starlette's supported keyword-only CORS configuration.

    Starlette remains responsible for validating and enforcing these values.
    """

    allow_origins: Sequence[str]
    allow_methods: Sequence[str]
    allow_headers: Sequence[str]
    allow_credentials: bool
    allow_origin_regex: str | None
    expose_headers: Sequence[str]
    max_age: int


__all__ = [
    "CorsMiddleware",
    "HttpsRedirectMiddleware",
    "TrustedHostMiddleware",
    "TrustedProxyMiddleware",
]
