"""Define the public logging manager contract.

The manager controls channel selection and resource lifetime.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from titancore.contracts.logging.logger import Logger


@runtime_checkable
class LogManager(Protocol):
    """Describe channel selection and shared logging operations.

    The manager controls channel selection and resource lifetime.
    """

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message through the default channel.

        Args:
            level: Severity name or numeric logging level.
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def channel(self, name: str | None = None) -> Logger:
        """Return a configured logger channel.

        Args:
            name: Name used to select or register the requested item.
        """
        ...

    def stack(
        self,
        channels: Iterable[str],
        name: str | None = None,
    ) -> Logger:
        """Build a logger that writes to several channels.

        Args:
            channels: Channel names included in the stack.
            name: Name used to select or register the requested item.
        """
        ...

    def build(self, configuration: Mapping[str, object]) -> Logger:
        """Build an on-demand logger from channel configuration.

        Args:
            configuration: Settings for the channel or manager being configured.
        """
        ...

    def extend(
        self,
        driver: str,
        factory: Callable[[Mapping[str, object]], object],
    ) -> Self:
        """Register a custom driver factory.

        Register the custom channel factory with the active manager.
        """
        ...

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Add context shared by all channels.

        Args:
            context: Fields included with the message or subsequent records.
        """
        ...

    def without_context(self, *keys: str) -> Self:
        """Remove selected shared context keys.

        Subsequent records omit the previously attached context.
        """
        ...

    def get_context(self) -> dict[str, object]:
        """Return a copy of shared channel context.

        Returns:
            Context fields visible in the current execution context.
        """
        ...

    def flush_context(self) -> Self:
        """Remove all shared channel context.

        Context is cleared for the current execution context.
        """
        ...

    def flush(self) -> None:
        """Flush all configured channel handlers.

        Buffered output is sent to the configured destinations.
        """
        ...

    def close(self) -> None:
        """Close all configured channel handlers.

        Channels managed by this service are released during cleanup.
        """
        ...


__all__ = ["LogManager"]
