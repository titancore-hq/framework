"""Verify trusted proxy metadata through the public ASGI middleware.

These cases exercise the security boundary with production middleware code.
"""

from collections.abc import Sequence
from typing import cast

import pytest
from starlette.types import Message, Receive, Scope, Send

from titanspan.http import TrustedProxyMiddleware

pytestmark = pytest.mark.unit


class _ScopeRecorder:
    """Capture the scope that reaches a downstream ASGI application.

    This helper observes middleware behavior without replacing its parser.
    """

    def __init__(self) -> None:
        """Initialize an empty observation slot for one ASGI call.

        Each recorder belongs to one middleware test invocation.
        """
        self.scope: Scope | None = None

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        """Record downstream scope metadata without consuming request input.

        Args:
            scope: Request or connection metadata after middleware.
            receive: Unused ASGI receiver for this metadata-only test.
            send: Unused ASGI sender for this metadata-only test.
        """
        _ = receive, send
        self.scope = scope


async def _empty_receive() -> Message:
    """Return one empty request message for ASGI middleware invocation.

    The recorder does not consume the message, but the callable remains valid.
    """
    return {"type": "http.request", "body": b"", "more_body": False}


async def _discard_send(message: Message) -> None:
    """Discard an ASGI response message unused by metadata assertions.

    Args:
        message: Response event emitted by downstream middleware.
    """
    _ = message


def _make_scope(
    *,
    scope_type: str = "http",
    client: tuple[str, int] | None = ("10.0.0.1", 8080),
    server: tuple[str, int] | None = ("internal.example", 80),
    headers: tuple[tuple[bytes, bytes], ...] = (),
) -> Scope:
    """Create minimal ASGI metadata for trusted-proxy behavior assertions.

    Args:
        scope_type: HTTP or WebSocket scope kind.
        client: Direct peer address reported by the ASGI server.
        server: Local server address reported by the ASGI server.
        headers: Raw request header pairs in received order.
    """
    scope: dict[str, object] = {
        "type": scope_type,
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "ws" if scope_type == "websocket" else "http",
        "path": "/resource",
        "raw_path": b"/resource",
        "query_string": b"",
        "root_path": "",
        "headers": list(headers),
        "client": client,
        "server": server,
        "subprotocols": [],
        "extensions": {},
    }
    return cast("Scope", scope)


async def _run_proxy(
    scope: Scope,
    *,
    trusted_proxies: Sequence[str] = ("10.0.0.0/8",),
    trusted_headers: Sequence[str] = (
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-port",
        "x-forwarded-prefix",
        "x-forwarded-proto",
    ),
) -> Scope:
    """Return scope metadata observed after a production ASGI middleware call.

    Args:
        scope: Input scope supplied by the simulated ASGI server.
        trusted_proxies: Explicit peer network declarations.
        trusted_headers: Forwarded fields accepted from trusted peers.

    Raises:
        AssertionError: If middleware fails to invoke its downstream app.
    """
    recorder = _ScopeRecorder()
    middleware = TrustedProxyMiddleware(
        recorder,
        trusted_proxies=trusted_proxies,
        trusted_headers=trusted_headers,
    )
    await middleware(scope, _empty_receive, _discard_send)
    assert recorder.scope is not None
    return recorder.scope


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("forwarded", "expected"),
    [
        (b"203.0.113.8", ("203.0.113.8", 0)),
        (b"203.0.113.8:8443", ("203.0.113.8", 0)),
        (b"[2001:db8::8]", ("2001:db8::8", 0)),
        (b"[2001:db8::8]:8443", ("2001:db8::8", 0)),
        (b"2001:db8::8", ("2001:db8::8", 0)),
        (b"[2001:db8::8", ("10.0.0.1", 8080)),
        (b"[2001:db8::8]bad", ("10.0.0.1", 8080)),
        (b"[2001:db8::8]:0", ("10.0.0.1", 8080)),
        (b"not-an-ip", ("10.0.0.1", 8080)),
        (b"203.0.113.8:invalid", ("10.0.0.1", 8080)),
        (b"\xff", ("10.0.0.1", 8080)),
    ],
)
async def test_forwarded_client_requires_a_valid_ip_chain(
    forwarded: bytes,
    expected: tuple[str, int],
) -> None:
    """Accept canonical IP literals and retain the peer on malformed input.

    A forwarded token's optional numeric port never changes the client IP.
    """
    scope = _make_scope(
        headers=((b"x-forwarded-for", forwarded),),
    )

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-for",),
    )

    assert result["client"] == expected


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("forwarded", "expected_port"),
    [
        (b"1", 1),
        (b"65535", 65_535),
        (b"", None),
        (b"123456", None),
        (
            "\N{FULLWIDTH DIGIT EIGHT}\N{FULLWIDTH DIGIT ZERO}"
            "\N{FULLWIDTH DIGIT EIGHT}\N{FULLWIDTH DIGIT ZERO}".encode(),
            None,
        ),
        (b"http", None),
        (b"0", None),
        (b"65536", None),
    ],
)
async def test_forwarded_port_accepts_only_ascii_network_ports(
    forwarded: bytes,
    expected_port: int | None,
) -> None:
    """Use a forwarded port only when it is valid decimal ASCII input.

    Rejected values leave the original Host and server address unchanged.
    """
    scope = _make_scope(
        headers=(
            (b"host", b"internal.example"),
            (b"x-forwarded-port", forwarded),
        ),
    )

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-port",),
    )

    expected_host = (
        b"internal.example"
        if expected_port is None
        else f"internal.example:{expected_port}".encode()
    )
    assert (b"host", expected_host) in result["headers"]
    assert result["server"] == (
        ("internal.example", 80)
        if expected_port is None
        else ("internal.example", expected_port)
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("forwarded", "expected_hosts"),
    [
        (b" public.example", (b"public.example",)),
        (b"public.example ", (b"public.example",)),
        (b"public.example/path", (b"internal.example", b"duplicate.example")),
        (b"public.example?query", (b"internal.example", b"duplicate.example")),
        (
            b"public.example#fragment",
            (b"internal.example", b"duplicate.example"),
        ),
        (b"user@public.example", (b"internal.example", b"duplicate.example")),
        (
            b"public.example,attacker.example",
            (b"attacker.example",),
        ),
        (
            b"public.example:65536",
            (b"internal.example", b"duplicate.example"),
        ),
        (b":80", (b"internal.example", b"duplicate.example")),
        (b"public.example:0", (b"internal.example", b"duplicate.example")),
        (b"public.example:443", (b"public.example:443",)),
        (b"PUBLIC.example", (b"public.example",)),
        (b"[2001:db8::8]:443", (b"[2001:db8::8]:443",)),
        (b"[not-ip]", (b"internal.example", b"duplicate.example")),
        (
            b"[2001:db8::invalid]",
            (b"internal.example", b"duplicate.example"),
        ),
        (b"invalid_host", (b"internal.example", b"duplicate.example")),
        (b"bad\x7fhost", (b"internal.example", b"duplicate.example")),
        (
            b"[2001:db8::8]:not-a-port",
            (b"internal.example", b"duplicate.example"),
        ),
        (b"\xff", (b"internal.example", b"duplicate.example")),
    ],
)
async def test_forwarded_host_uses_a_valid_nearest_authority(
    forwarded: bytes,
    expected_hosts: tuple[bytes, ...],
) -> None:
    """Reject malformed authority syntax and select the nearest host value.

    Comma-separated forwarded hosts use their final trimmed authority value.
    """
    scope = _make_scope(
        headers=(
            (b"host", b"internal.example"),
            (b"HOST", b"duplicate.example"),
            (b"x-forwarded-host", forwarded),
        ),
    )

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-host",),
    )

    host_values = [
        value for name, value in result["headers"] if name.lower() == b"host"
    ]
    assert host_values == list(expected_hosts)


@pytest.mark.anyio
async def test_forwarded_headers_use_last_value_and_add_one_host() -> None:
    """Use the nearest value and add one Host field when none is present.

    Existing non-Host fields retain their order after duplicate collapse.
    """
    scope = _make_scope(
        headers=(
            (b"x-forwarded-for", b"203.0.113.1, 10.0.0.2"),
            (b"x-forwarded-for", b"198.51.100.3"),
            (b"x-forwarded-host", b"public.example"),
        ),
    )

    result = await _run_proxy(scope)

    assert result["client"] == ("198.51.100.3", 0)
    assert result["headers"] == [
        (b"x-forwarded-for", b"203.0.113.1, 10.0.0.2"),
        (b"x-forwarded-for", b"198.51.100.3"),
        (b"x-forwarded-host", b"public.example"),
        (b"host", b"public.example"),
    ]


@pytest.mark.anyio
async def test_forwarded_port_updates_server_when_host_is_absent() -> None:
    """Update available server metadata without inventing a Host header.

    Missing server metadata remains absent while request headers stay intact.
    """
    scope = _make_scope(
        server=("internal.example", 80),
        headers=((b"x-forwarded-port", b"8443"),),
    )

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-port",),
    )

    assert result["server"] == ("internal.example", 8443)
    assert result["headers"] == [(b"x-forwarded-port", b"8443")]

    without_server = _make_scope(
        server=None,
        headers=((b"x-forwarded-port", b"8443"),),
    )
    result_without_server = await _run_proxy(
        without_server,
        trusted_headers=("x-forwarded-port",),
    )
    assert result_without_server["server"] is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("forwarded", "expected_root"),
    [
        (None, ""),
        (b"relative", ""),
        (b"//attacker.example", ""),
        (b"/../secret", ""),
        (b"/a/./b", ""),
        (b"/unsafe\\path", ""),
        (b"/search?secret", ""),
        (b"/bad\x7fpath", ""),
        (b"\xff", ""),
        (b"/", ""),
        (b"/edge/v1", "/edge/v1"),
    ],
)
async def test_forwarded_prefix_requires_a_safe_absolute_path(
    forwarded: bytes | None,
    expected_root: str,
) -> None:
    """Accept a safe path prefix and reject traversal or authority syntax.

    Invalid proxy input leaves the application's root path untouched.
    """
    headers = () if forwarded is None else ((b"x-forwarded-prefix", forwarded),)
    scope = _make_scope(headers=headers)

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-prefix",),
    )

    assert result["root_path"] == expected_root


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("forwarded", "expected"),
    [(b"https", "wss"), (b"http", "ws"), (b"ftp", "ws")],
)
async def test_websocket_scheme_uses_only_supported_forwarded_values(
    forwarded: bytes,
    expected: str,
) -> None:
    """Translate secure HTTP schemes to their WebSocket equivalents.

    Unsupported protocols do not rewrite the original WebSocket scheme.
    """
    scope = _make_scope(
        scope_type="websocket",
        headers=((b"x-forwarded-proto", forwarded),),
    )

    result = await _run_proxy(
        scope,
        trusted_headers=("x-forwarded-proto",),
    )

    assert result["scheme"] == expected


@pytest.mark.anyio
async def test_invalid_proxy_peers_ignore_forwarded_values() -> None:
    """Ignore forwarding metadata unless the direct peer matches trust policy.

    The wildcard path is available only when explicitly selected.
    """
    for peer in ("192.0.2.20", "proxy-name"):
        scope = _make_scope(
            client=(peer, 8080),
            headers=((b"x-forwarded-for", b"203.0.113.8"),),
        )
        result = await _run_proxy(
            scope,
            trusted_headers=("x-forwarded-for",),
        )
        assert result is scope
        assert result["client"] == (peer, 8080)

    trust_all = _make_scope(
        client=("proxy-name", 8080),
        headers=((b"x-forwarded-for", b"203.0.113.8"),),
    )
    trusted_result = await _run_proxy(
        trust_all,
        trusted_proxies=("*",),
        trusted_headers=("x-forwarded-for",),
    )
    assert trusted_result["client"] == ("203.0.113.8", 0)


@pytest.mark.anyio
async def test_client_header_allowlist_and_trusted_proxy_chain() -> None:
    """Honor the field allowlist and peel a chain of trusted proxy addresses.

    The last trusted address is used only when no untrusted hop is present.
    """
    denied = _make_scope(
        headers=((b"x-forwarded-for", b"203.0.113.8"),),
    )
    denied_result = await _run_proxy(denied, trusted_headers=())
    assert denied_result["client"] == ("10.0.0.1", 8080)

    all_trusted = _make_scope(
        headers=((b"x-forwarded-for", b"10.0.0.2, 10.0.0.3"),),
    )
    trusted_result = await _run_proxy(
        all_trusted,
        trusted_headers=("x-forwarded-for",),
    )
    assert trusted_result["client"] == ("10.0.0.2", 0)
