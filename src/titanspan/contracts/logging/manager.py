"""Define the public logging manager contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from titanspan.contracts.logging.logger import Logger


@runtime_checkable
class LogManager(Protocol):
    """Describe channel selection and shared logging operations.

    This declaration defines a documented Titanspan boundary.
    """

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message through the default channel.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def channel(self, name: str | None = None) -> Logger:
        """Return a configured logger channel.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def driver(self, name: str | None = None) -> Logger:
        """Return a configured logger driver.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def stack(
        self,
        channels: Iterable[str],
        name: str | None = None,
    ) -> Logger:
        """Build a logger that writes to several channels.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def build(self, configuration: Mapping[str, object]) -> Logger:
        """Build an on-demand logger from channel configuration.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def extend(
        self,
        driver: str,
        factory: Callable[[Mapping[str, object]], object],
    ) -> Self:
        """Register a custom driver factory.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Add context shared by all channels.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def without_context(self, *keys: str) -> Self:
        """Remove selected shared context keys.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def get_context(self) -> dict[str, object]:
        """Return a copy of shared channel context.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def flush_context(self) -> Self:
        """Remove all shared channel context.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def flush(self) -> None:
        """Flush all configured channel handlers.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def close(self) -> None:
        """Close all configured channel handlers.

        This declaration defines a documented Titanspan boundary.
        """
        ...


__all__ = ["LogManager"]
