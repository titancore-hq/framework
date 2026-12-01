"""Define the public logger contract.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Mapping


@runtime_checkable
class Logger(Protocol):
    """Describe the framework-shaped logger methods used by applications.

    This declaration defines a documented Titanspan boundary.
    """

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message at the requested level.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def emergency(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an emergency message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def alert(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an alert message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def critical(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def error(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def warning(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a warning message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def notice(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a notice message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def info(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def debug(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a debug message.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def exception(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message with the active exception information.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Add shared context to future messages.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def without_context(self, *keys: str) -> Self:
        """Remove selected shared context keys.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def get_context(self) -> dict[str, object]:
        """Return a copy of the shared context.

        This declaration defines a documented Titanspan boundary.
        """
        ...

    def flush_context(self) -> Self:
        """Remove all shared context.

        This declaration defines a documented Titanspan boundary.
        """
        ...


__all__ = ["Logger"]
