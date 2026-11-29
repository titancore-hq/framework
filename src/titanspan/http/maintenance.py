"""Manage application-owned runtime maintenance state.

Console commands and HTTP middleware share one atomically persisted value.
"""

import json
from contextlib import suppress
from dataclasses import dataclass, field, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast
from urllib.parse import unquote, urlsplit, urlunsplit

import anyio

from titanspan.contracts.foundation import ApplicationPaths

_MAINTENANCE_PATH = ("storage", "framework", "maintenance")
_ENABLED_STATE = "enabled"
_DISABLED_STATE = "disabled"
_INVALID_STATE_IS_ENABLED = True
_STATE_FIELDS = frozenset(
    {"enabled", "retry_after", "refresh", "redirect", "status", "secret"}
)
_INVALID_MAINTENANCE_REDIRECT = (
    "Maintenance redirects must be safe application-local paths."
)
_INVALID_BYPASS_SEGMENT = "Maintenance secrets must be URL-safe path segments."
_INVALID_MAINTENANCE_STATUS = (
    "Maintenance status must be a final HTTP status from 200 through 599."
)
_INVALID_ENABLED_STATE = "Maintenance enabled state must be boolean."
_INVALID_RETRY_GUIDANCE = "Maintenance retry guidance must be text."
_INVALID_RETRY_CONTROLS = "Maintenance retry guidance contains controls."
_INVALID_REFRESH = "Maintenance refresh must be a positive integer."
_MAX_MAINTENANCE_SECRET_LENGTH = 128
_MIN_FINAL_HTTP_STATUS = 200
_MAX_HTTP_STATUS = 599
_ASCII_CONTROL_START = 32
_ASCII_DELETE = 127
_SAFE_BYPASS_SEGMENT_CHARS = frozenset(
    "-._~0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
)


@dataclass(frozen=True, slots=True)
class MaintenanceMode:
    """Describe the effective maintenance policy for one application.

    Attributes:
        enabled: Whether requests should be short-circuited.
        retry_after: Optional seconds or HTTP date sent to clients.
        refresh: Optional browser refresh delay in seconds.
        redirect: Optional application-local maintenance path.
        status: HTTP status used for non-redirect maintenance responses.
        secret: Optional URL-safe path segment that grants a bypass cookie.
    """

    enabled: bool
    retry_after: str | None = None
    refresh: int | None = None
    redirect: str | None = None
    status: int = 503
    secret: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        """Validate state before it reaches disk or response headers.

        Raises:
            ValueError: If any maintenance option violates its HTTP boundary.
        """
        if type(self.enabled) is not bool:
            raise ValueError(_INVALID_ENABLED_STATE)
        if self.retry_after is not None:
            if type(self.retry_after) is not str or not self.retry_after:
                raise ValueError(_INVALID_RETRY_GUIDANCE)
            if any(
                ord(character) < _ASCII_CONTROL_START
                or ord(character) == _ASCII_DELETE
                for character in self.retry_after
            ):
                raise ValueError(_INVALID_RETRY_CONTROLS)
        if self.refresh is not None and (
            type(self.refresh) is not int or self.refresh <= 0
        ):
            raise ValueError(_INVALID_REFRESH)
        if (
            type(self.status) is not int
            or not _MIN_FINAL_HTTP_STATUS <= self.status <= _MAX_HTTP_STATUS
        ):
            raise ValueError(_INVALID_MAINTENANCE_STATUS)
        if self.redirect is not None:
            object.__setattr__(
                self,
                "redirect",
                _normalize_redirect(self.redirect),
            )
        if self.secret is not None and (
            type(self.secret) is not str
            or not self.secret.isascii()
            or not self.secret
            or len(self.secret) > _MAX_MAINTENANCE_SECRET_LENGTH
            or any(
                character not in _SAFE_BYPASS_SEGMENT_CHARS
                for character in self.secret
            )
        ):
            raise ValueError(_INVALID_BYPASS_SEGMENT)


class MaintenanceState:
    """Persist and read one application's runtime maintenance override.

    The state marker is shared by Console commands and HTTP middleware that
    use the same application root.
    """

    def __init__(self, paths: ApplicationPaths) -> None:
        """Resolve the marker beneath the trusted application storage root.

        Args:
            paths: Canonical path resolver owned by Foundation.
        """
        self._marker_path = paths.path(*_MAINTENANCE_PATH)

    async def current(self, *, default: MaintenanceMode) -> MaintenanceMode:
        """Return the effective persisted state or the application default.

        Args:
            default: Application policy used when no override exists.

        Returns:
            Validated state suitable for one request's maintenance decision.
        """
        return await anyio.to_thread.run_sync(
            self._read_override,
            default,
            abandon_on_cancel=False,
        )

    async def is_enabled(self, *, default: bool) -> bool:
        """Return whether persisted or configured maintenance is active.

        Args:
            default: Configured state used when no marker exists.

        Returns:
            Whether requests should receive the maintenance response.
        """
        mode = await self.current(default=MaintenanceMode(default))
        return mode.enabled

    async def enable(
        self,
        *,
        retry_after: str | None = None,
        refresh: int | None = None,
        redirect: str | None = None,
        status: int = 503,
        secret: str | None = None,
    ) -> None:
        """Persist maintenance state and its validated request policy.

        The replacement is atomic so concurrent requests see one complete
        state value while Console changes maintenance mode.

        Args:
            retry_after: Optional seconds or HTTP date for response headers.
            refresh: Optional positive browser refresh delay.
            redirect: Optional local path for non-JSON requests.
            status: Final status for requests that are not redirected.
            secret: Optional URL-safe path segment for temporary bypass.

        Raises:
            ValueError: If an option is unsafe or outside its valid range.
            OSError: If storage cannot create or replace the state marker.
        """
        mode = MaintenanceMode(
            enabled=True,
            retry_after=retry_after,
            refresh=refresh,
            redirect=redirect,
            status=status,
            secret=secret,
        )
        payload = json.dumps(
            {
                "enabled": mode.enabled,
                "retry_after": mode.retry_after,
                "refresh": mode.refresh,
                "redirect": mode.redirect,
                "status": mode.status,
                "secret": mode.secret,
            },
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        await anyio.to_thread.run_sync(
            self._write_override,
            payload,
            abandon_on_cancel=False,
        )

    async def disable(self) -> None:
        """Persist a disabled override and clear runtime maintenance options.

        This explicit value can turn off a maintenance default from config.
        """
        await anyio.to_thread.run_sync(
            self._write_override,
            _DISABLED_STATE,
            abandon_on_cancel=False,
        )

    def _read_override(self, default: MaintenanceMode) -> MaintenanceMode:
        """Read one complete override, failing closed on unreadable data.

        Args:
            default: Configured state used when no marker exists.
        """
        try:
            value = self._marker_path.read_text(encoding="ascii")
        except FileNotFoundError:
            return default
        except (OSError, UnicodeError):
            return replace(default, enabled=_INVALID_STATE_IS_ENABLED)
        if value == _ENABLED_STATE:
            return replace(default, enabled=True)
        if value == _DISABLED_STATE:
            return replace(default, enabled=False)
        return _decode_override(value, default)

    def _write_override(self, value: str) -> None:
        """Atomically replace the maintenance marker within its directory.

        Args:
            value: Validated state value encoded as ASCII text.

        Raises:
            OSError: If storage cannot create or replace the state marker.
        """
        self._marker_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with NamedTemporaryFile(
                mode="w",
                encoding="ascii",
                dir=self._marker_path.parent,
                prefix=".maintenance-",
                delete=False,
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(value)
            temporary_path.replace(self._marker_path)
        except OSError:
            if temporary_path is not None:
                with suppress(OSError):
                    temporary_path.unlink(missing_ok=True)
            raise

    _marker_path: Path


def _decode_override(
    value: str,
    default: MaintenanceMode,
) -> MaintenanceMode:
    """Decode and validate one JSON maintenance override.

    Args:
        value: Persisted marker contents other than the legacy literals.
        default: Application policy used if decoding fails.

    Returns:
        The parsed override or a fail-closed enabled state.
    """
    try:
        decoded = json.loads(value)
    except (TypeError, ValueError):
        return replace(default, enabled=_INVALID_STATE_IS_ENABLED)
    if not isinstance(decoded, dict):
        return replace(default, enabled=_INVALID_STATE_IS_ENABLED)
    state = cast("dict[str, object]", decoded)
    if len(state) != len(_STATE_FIELDS) or any(
        key not in _STATE_FIELDS for key in state
    ):
        return replace(default, enabled=_INVALID_STATE_IS_ENABLED)
    enabled = state["enabled"]
    retry_after = state["retry_after"]
    refresh = state["refresh"]
    redirect = state["redirect"]
    status = state["status"]
    secret = state["secret"]
    if (
        type(enabled) is not bool
        or (retry_after is not None and type(retry_after) is not str)
        or (refresh is not None and type(refresh) is not int)
        or (redirect is not None and type(redirect) is not str)
        or type(status) is not int
        or (secret is not None and type(secret) is not str)
    ):
        return replace(default, enabled=_INVALID_STATE_IS_ENABLED)
    try:
        return MaintenanceMode(
            enabled=enabled,
            retry_after=(
                default.retry_after if retry_after is None else retry_after
            ),
            refresh=default.refresh if refresh is None else refresh,
            redirect=redirect,
            status=status,
            secret=secret,
        )
    except ValueError:
        return replace(default, enabled=_INVALID_STATE_IS_ENABLED)


def _normalize_redirect(value: object) -> str:
    """Normalize and validate an application-local redirect destination.

    Args:
        value: Redirect path supplied by a command or persisted state.

    Returns:
        A rooted path with its optional query string preserved.

    Raises:
        ValueError: If the destination is external, malformed, or unsafe.
    """
    if not isinstance(value, str) or not value:
        raise ValueError(_INVALID_MAINTENANCE_REDIRECT)
    try:
        parsed = urlsplit(value)
    except ValueError as error:
        raise ValueError(_INVALID_MAINTENANCE_REDIRECT) from error
    path = parsed.path or "/"
    if not path.startswith("/"):
        path = f"/{path}"
    decoded = unquote(path)
    if (
        parsed.scheme
        or parsed.netloc
        or parsed.fragment
        or decoded.startswith("//")
        or "\\" in decoded
        or any(
            ord(character) <= _ASCII_CONTROL_START
            or ord(character) == _ASCII_DELETE
            for character in value
        )
        or any(segment in {".", ".."} for segment in decoded.split("/"))
    ):
        raise ValueError(_INVALID_MAINTENANCE_REDIRECT)
    normalized_path = "/" if path == "/" else f"/{path.strip('/')}"
    return urlunsplit(("", "", normalized_path, parsed.query, ""))


__all__ = ["MaintenanceMode", "MaintenanceState"]
