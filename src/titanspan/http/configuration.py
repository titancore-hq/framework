"""Validate HTTP service settings read from the canonical config repository.

Configuration is parsed once during application composition and shared by
the request boundary and pooled outgoing clients.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from titanspan.http._headers import validate_header
from titanspan.http.exceptions import HttpConfigurationError

if TYPE_CHECKING:
    from titanspan.contracts.config import ConfigReader

_DEFAULT_BODY_LIMIT = 10 * 1024 * 1024
_DEFAULT_TRIM_EXCEPTIONS = (
    "current_password",
    "password",
    "password_confirmation",
)
_DEFAULT_TRUSTED_PROXY_HEADERS = (
    "x-forwarded-for",
    "x-forwarded-host",
    "x-forwarded-port",
    "x-forwarded-proto",
    "x-forwarded-prefix",
)
_TRUSTED_PROXY_HEADERS = frozenset(_DEFAULT_TRUSTED_PROXY_HEADERS)
_TRUSTED_PROXIES_ERROR = (
    "[http.server.trusted_proxies] must contain IP addresses or networks."
)
_TRUSTED_PROXY_HEADERS_ERROR = (
    "[http.server.trusted_proxy_headers] contains an unsupported header."
)
_MAINTENANCE_EXCEPTIONS_ERROR = (
    "[http.server.maintenance_exceptions] must contain safe absolute paths."
)
# CSP depends on app assets and HSTS depends on trusted TLS termination.
_DEFAULT_SECURITY_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("X-Permitted-Cross-Domain-Policies", "none"),
    ("X-XSS-Protection", "0"),
)
_SECURITY_HEADERS_ERROR = (
    "[http.server.security_headers] must map header names to strings or null."
)
_KEEPALIVE_EXCEEDS_CONNECTIONS_ERROR = (
    "[http.client.max_keepalive_connections] cannot exceed "
    "[http.client.max_connections]."
)


@dataclass(frozen=True, slots=True)
class ServerConfiguration:
    """Hold request size and multipart parser limits.

    Attributes:
        max_body_size: Maximum request bytes consumed by the HTTP adapter.
        max_form_files: Maximum uploaded files accepted in one form.
        max_form_fields: Maximum non-file form fields accepted.
        max_part_size: Maximum size of a non-file multipart part.
        trim_strings: Whether parsed request strings are trimmed.
        convert_empty_strings_to_null: Whether empty strings become ``None``.
        trim_exceptions: Input paths whose string values are not trimmed.
        trusted_proxies: IP addresses or networks allowed to set proxy headers.
        trusted_proxy_headers: Forwarded fields accepted from trusted proxies.
        maintenance_enabled: Whether canonical applications reject requests.
        maintenance_retry_after: Optional maintenance retry delay in seconds.
        maintenance_refresh: Optional browser refresh delay in seconds.
        maintenance_exceptions: Absolute path patterns allowed during outage.
        security_headers: Header defaults applied to native HTTP responses.
    """

    max_body_size: int = _DEFAULT_BODY_LIMIT
    max_form_files: int = 100
    max_form_fields: int = 1000
    max_part_size: int = 1024 * 1024
    trim_strings: bool = True
    convert_empty_strings_to_null: bool = True
    trim_exceptions: tuple[str, ...] = _DEFAULT_TRIM_EXCEPTIONS
    trusted_proxies: tuple[str, ...] = ()
    trusted_proxy_headers: tuple[str, ...] = _DEFAULT_TRUSTED_PROXY_HEADERS
    maintenance_enabled: bool = False
    maintenance_retry_after: int | None = None
    maintenance_refresh: int | None = None
    maintenance_exceptions: tuple[str, ...] = ()
    security_headers: tuple[tuple[str, str], ...] = _DEFAULT_SECURITY_HEADERS


@dataclass(frozen=True, slots=True)
class ClientConfiguration:
    """Hold connection-pool and transport defaults for one application.

    Attributes:
        timeout: Default total request timeout in seconds.
        connect_timeout: Default connection-establishment timeout.
        max_connections: Maximum active transport connections.
        max_keepalive_connections: Maximum idle pooled connections.
        keepalive_expiry: Idle connection lifetime in seconds.
        follow_redirects: Whether redirects are followed by default.
        verify_tls: Whether TLS certificates are validated.
        base_url: Optional prefix applied by pending requests.
        http2: Whether HTTP/2 negotiation is enabled.
    """

    timeout: float = 5.0
    connect_timeout: float = 5.0
    max_connections: int = 100
    max_keepalive_connections: int = 20
    keepalive_expiry: float = 5.0
    follow_redirects: bool = False
    verify_tls: bool = True
    base_url: str = ""
    http2: bool = False


@dataclass(frozen=True, slots=True)
class HttpConfiguration:
    """Group validated server and client defaults for one application.

    Settings are validated before creating application-owned clients.
    """

    server: ServerConfiguration
    client: ClientConfiguration

    @classmethod
    def from_repository(cls, repository: ConfigReader) -> HttpConfiguration:
        """Read and validate the canonical ``http`` configuration namespace.

        Args:
            repository: Read-only configuration capability owned by the app.

        Returns:
            Immutable defaults shared by incoming and outgoing HTTP services.

        Raises:
            HttpConfigurationError: If a configured value has the wrong type
                or violates a positive-value constraint.
        """
        server = ServerConfiguration(
            max_body_size=_positive_int(
                repository.get(
                    "http.server.max_body_size",
                    _DEFAULT_BODY_LIMIT,
                ),
                "http.server.max_body_size",
            ),
            max_form_files=_positive_int(
                repository.get("http.server.max_form_files", 100),
                "http.server.max_form_files",
            ),
            max_form_fields=_positive_int(
                repository.get("http.server.max_form_fields", 1000),
                "http.server.max_form_fields",
            ),
            max_part_size=_positive_int(
                repository.get("http.server.max_part_size", 1024 * 1024),
                "http.server.max_part_size",
            ),
            trim_strings=_boolean(
                repository.get("http.server.trim_strings", True),
                "http.server.trim_strings",
            ),
            convert_empty_strings_to_null=_boolean(
                repository.get(
                    "http.server.convert_empty_strings_to_null",
                    True,
                ),
                "http.server.convert_empty_strings_to_null",
            ),
            trim_exceptions=_string_sequence(
                repository.get(
                    "http.server.trim_exceptions",
                    _DEFAULT_TRIM_EXCEPTIONS,
                ),
                "http.server.trim_exceptions",
            ),
            trusted_proxies=_trusted_proxies(
                repository.get("http.server.trusted_proxies", ()),
            ),
            trusted_proxy_headers=_trusted_proxy_headers(
                repository.get(
                    "http.server.trusted_proxy_headers",
                    _DEFAULT_TRUSTED_PROXY_HEADERS,
                ),
            ),
            maintenance_enabled=_boolean(
                repository.get("http.server.maintenance_enabled", False),
                "http.server.maintenance_enabled",
            ),
            maintenance_retry_after=_optional_positive_int(
                repository.get(
                    "http.server.maintenance_retry_after",
                    None,
                ),
                "http.server.maintenance_retry_after",
            ),
            maintenance_refresh=_optional_positive_int(
                repository.get("http.server.maintenance_refresh", None),
                "http.server.maintenance_refresh",
            ),
            maintenance_exceptions=_maintenance_exceptions(
                repository.get("http.server.maintenance_exceptions", ()),
            ),
            security_headers=_security_headers(
                repository.get("http.server.security_headers", {}),
            ),
        )
        client = ClientConfiguration(
            timeout=_positive_float(
                repository.get("http.client.timeout", 5.0),
                "http.client.timeout",
            ),
            connect_timeout=_positive_float(
                repository.get("http.client.connect_timeout", 5.0),
                "http.client.connect_timeout",
            ),
            max_connections=_positive_int(
                repository.get("http.client.max_connections", 100),
                "http.client.max_connections",
            ),
            max_keepalive_connections=_positive_int(
                repository.get(
                    "http.client.max_keepalive_connections",
                    20,
                ),
                "http.client.max_keepalive_connections",
            ),
            keepalive_expiry=_positive_float(
                repository.get("http.client.keepalive_expiry", 5.0),
                "http.client.keepalive_expiry",
            ),
            follow_redirects=_boolean(
                repository.get("http.client.follow_redirects", False),
                "http.client.follow_redirects",
            ),
            verify_tls=_boolean(
                repository.get("http.client.verify_tls", True),
                "http.client.verify_tls",
            ),
            base_url=_string(
                repository.get("http.client.base_url", ""),
                "http.client.base_url",
            ),
            http2=_boolean(
                repository.get("http.client.http2", False),
                "http.client.http2",
            ),
        )
        if client.max_keepalive_connections > client.max_connections:
            raise HttpConfigurationError(_KEEPALIVE_EXCEEDS_CONNECTIONS_ERROR)
        return cls(server=server, client=client)


def _positive_int(value: object, key: str) -> int:
    """Validate a positive integer without accepting boolean values.

    Args:
        value: Value read from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        The validated positive integer.

    Raises:
        HttpConfigurationError: If the value is not a positive integer.
    """
    if type(value) is not int or value <= 0:
        message = f"[{key}] must be a positive integer."
        raise HttpConfigurationError(message)
    return value


def _positive_float(value: object, key: str) -> float:
    """Validate a positive numeric timeout without accepting booleans.

    Args:
        value: Value read from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        The validated value represented as a float.

    Raises:
        HttpConfigurationError: If the value is not positive and numeric.
    """
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or value <= 0
    ):
        message = f"[{key}] must be a positive number."
        raise HttpConfigurationError(message)
    return float(value)


def _boolean(value: object, key: str) -> bool:
    """Validate one boolean configuration value strictly.

    Args:
        value: Value read from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        The validated boolean.

    Raises:
        HttpConfigurationError: If the value is not exactly a boolean.
    """
    if type(value) is not bool:
        message = f"[{key}] must be a boolean."
        raise HttpConfigurationError(message)
    return value


def _string_sequence(value: object, key: str) -> tuple[str, ...]:
    """Validate non-empty string patterns from one configuration value.

    Args:
        value: Candidate sequence read from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        An immutable tuple of patterns.

    Raises:
        HttpConfigurationError: If any item is empty or not a string.
    """
    if isinstance(value, str) or not isinstance(value, Sequence):
        message = f"[{key}] must be a sequence of non-empty strings."
        raise HttpConfigurationError(message)
    items = cast("Sequence[object]", value)
    values: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item:
            message = f"[{key}] must be a sequence of non-empty strings."
            raise HttpConfigurationError(message)
        values.append(item)
    return tuple(values)


def _trusted_proxies(value: object) -> tuple[str, ...]:
    """Validate and canonicalize explicitly trusted proxy addresses.

    Args:
        value: Candidate IP addresses or network declarations.

    Returns:
        Canonical IP network strings, or ``("*",)`` for explicit trust-all.

    Raises:
        HttpConfigurationError: If a declaration is malformed or ambiguous.
    """
    values = _string_sequence(value, "http.server.trusted_proxies")
    if "*" in values:
        if values == ("*",):
            return values
        raise HttpConfigurationError(_TRUSTED_PROXIES_ERROR)

    try:
        networks = (
            str(ipaddress.ip_network(address, strict=False))
            for address in values
        )
        return tuple(dict.fromkeys(networks))
    except ValueError as error:
        raise HttpConfigurationError(_TRUSTED_PROXIES_ERROR) from error


def _trusted_proxy_headers(value: object) -> tuple[str, ...]:
    """Validate the forwarded fields accepted from trusted proxies.

    Args:
        value: Candidate header names from the server configuration.

    Returns:
        Unique case-insensitive header names in declaration order.

    Raises:
        HttpConfigurationError: If a header is not supported.
    """
    values = _string_sequence(
        value,
        "http.server.trusted_proxy_headers",
    )
    headers = tuple(value.casefold() for value in values)
    if any(header not in _TRUSTED_PROXY_HEADERS for header in headers):
        raise HttpConfigurationError(_TRUSTED_PROXY_HEADERS_ERROR)
    return tuple(dict.fromkeys(headers))


def _optional_positive_int(value: object, key: str) -> int | None:
    """Validate an optional positive maintenance delay.

    Args:
        value: Candidate integer value from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        A positive integer or ``None`` when the option is absent.

    Raises:
        HttpConfigurationError: If a supplied value is not positive.
    """
    if value is None:
        return None
    return _positive_int(value, key)


def _maintenance_exceptions(value: object) -> tuple[str, ...]:
    """Validate application paths exempt from maintenance responses.

    Args:
        value: Candidate path patterns from configuration.

    Returns:
        Unique path patterns in declaration order.

    Raises:
        HttpConfigurationError: If a pattern could escape a URL path.
    """
    values = _string_sequence(
        value,
        "http.server.maintenance_exceptions",
    )
    if any(
        not path.startswith("/")
        or any(char in path for char in "\\?#")
        or any(not char.isprintable() or char.isspace() for char in path)
        or any(segment in {".", ".."} for segment in path.split("/"))
        for path in values
    ):
        raise HttpConfigurationError(_MAINTENANCE_EXCEPTIONS_ERROR)
    return tuple(dict.fromkeys(values))


def _string(value: object, key: str) -> str:
    """Validate a string configuration value.

    Args:
        value: Value read from configuration.
        key: Safe configuration path used in the error message.

    Returns:
        The validated string.

    Raises:
        HttpConfigurationError: If the value is not a string.
    """
    if not isinstance(value, str):
        message = f"[{key}] must be a string."
        raise HttpConfigurationError(message)
    return value


def _security_headers(value: object) -> tuple[tuple[str, str], ...]:
    """Overlay validated header values on the secure defaults.

    Null values remove one default. Header names match case-insensitively.

    Args:
        value: Header overrides read from the canonical config repository.

    Returns:
        Immutable ordered header pairs for one application.

    Raises:
        HttpConfigurationError: If the mapping contains unsafe values.
    """
    if not isinstance(value, Mapping):
        raise HttpConfigurationError(_SECURITY_HEADERS_ERROR)

    headers = {
        name.casefold(): (name, header_value)
        for name, header_value in _DEFAULT_SECURITY_HEADERS
    }
    items = cast("Mapping[object, object]", value)
    for name, header_value in items.items():
        if not isinstance(name, str) or (
            header_value is not None and not isinstance(header_value, str)
        ):
            raise HttpConfigurationError(_SECURITY_HEADERS_ERROR)
        try:
            validate_header(name, "" if header_value is None else header_value)
        except ValueError as error:
            raise HttpConfigurationError(_SECURITY_HEADERS_ERROR) from error
        normalized = name.casefold()
        if header_value is None:
            headers.pop(normalized, None)
        else:
            headers[normalized] = (name, header_value)
    return tuple(headers.values())


__all__ = [
    "ClientConfiguration",
    "HttpConfiguration",
    "ServerConfiguration",
]
