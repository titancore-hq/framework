"""Manage application-owned runtime maintenance state.

The application storage marker lets Console and HTTP share one state across
process restarts without introducing a global runtime registry.
"""

from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

import anyio

from titanspan.contracts.foundation import ApplicationPaths

_MAINTENANCE_PATH = ("storage", "framework", "maintenance")
_ENABLED_STATE = "enabled"
_DISABLED_STATE = "disabled"
_INVALID_STATE_IS_ENABLED = True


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

    async def is_enabled(self, *, default: bool) -> bool:
        """Return the persisted value or the application config default.

        Args:
            default: Configured state used when no runtime override exists.

        Returns:
            Whether requests should receive the maintenance response.
        """
        return await anyio.to_thread.run_sync(
            self._read_override,
            default,
            abandon_on_cancel=False,
        )

    async def enable(self) -> None:
        """Persist an enabled override for this application.

        The replacement is atomic so concurrent requests see one complete
        state value while Console changes maintenance mode.
        """
        await anyio.to_thread.run_sync(
            self._write_override,
            _ENABLED_STATE,
            abandon_on_cancel=False,
        )

    async def disable(self) -> None:
        """Persist a disabled override for this application.

        This explicit value can turn off a maintenance default from config.
        """
        await anyio.to_thread.run_sync(
            self._write_override,
            _DISABLED_STATE,
            abandon_on_cancel=False,
        )

    def _read_override(self, default: bool) -> bool:
        """Read one complete override, failing closed on unreadable data.

        Args:
            default: Configured state used when no marker exists.
        """
        try:
            value = self._marker_path.read_text(encoding="ascii")
        except FileNotFoundError:
            return default
        except OSError:
            return _INVALID_STATE_IS_ENABLED
        if value == _ENABLED_STATE:
            return True
        if value == _DISABLED_STATE:
            return False
        return _INVALID_STATE_IS_ENABLED

    def _write_override(self, value: str) -> None:
        """Atomically replace the maintenance marker within its directory.

        Args:
            value: Validated enabled or disabled state value.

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


__all__ = ["MaintenanceState"]
