"""Keep structured logging context local to each execution context.

Copy-on-write updates isolate sibling requests and asynchronous tasks.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


class LogContext:
    """Store structured values associated with a logger or channel manager.

    Each operation installs a new mapping for the current execution context.
    """

    def __init__(self) -> None:
        """Create an empty logging context.

        A context obtains its first mapping when a caller adds values.
        """
        self._values: ContextVar[dict[str, object] | None] = ContextVar(
            "titancore_log_context",
            default=None,
        )

    def get(self) -> dict[str, object]:
        """Copy the values visible in the current execution context.

        The caller may safely mutate the returned mapping.
        """
        return dict(self._values.get() or {})

    def update(self, values: Mapping[str, object]) -> None:
        """Add or replace contextual values.

        Sibling tasks retain the mapping they inherited.
        """
        self._values.set(self.get() | dict(values))

    def remove(self, keys: tuple[str, ...]) -> None:
        """Remove the supplied keys from the current context.

        Absent keys are ignored.
        """
        self._values.set(
            {
                key: value
                for key, value in self.get().items()
                if key not in keys
            },
        )

    def clear(self) -> None:
        """Clear the values for the current context.

        Existing sibling contexts keep their values.
        """
        self._values.set(None)


__all__ = ["LogContext"]
