"""Define the public logger contract.

Logging implementations use the same severity and context conventions.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping


@runtime_checkable
class Logger(Protocol):
    """Describe the framework-shaped logger methods used by applications.

    Logging implementations use the same severity and context conventions.
    """

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message at the requested level.

        Args:
            level: Severity name or numeric logging level.
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def emergency(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an emergency message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def alert(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an alert message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def critical(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def error(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def warning(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a warning message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def notice(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a notice message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def info(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def debug(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a debug message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def exception(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message with the active exception information.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        ...

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Add shared context to future messages.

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
        """Return a copy of the shared context.

        Returns:
            Context fields visible in the current execution context.
        """
        ...

    def flush_context(self) -> Self:
        """Remove all shared context.

        Context is cleared for the current execution context.
        """
        ...


__all__ = ["Logger"]
