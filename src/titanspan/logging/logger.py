"""Provide the small application logger used by logging channels.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

import logging as _logging
from typing import TYPE_CHECKING, Self

from titanspan.contracts.logging import Logger as LoggerContract

if TYPE_CHECKING:
    from collections.abc import Mapping

_LEVELS = {
    "emergency": _logging.CRITICAL,
    "alert": _logging.CRITICAL,
    "critical": _logging.CRITICAL,
    "error": _logging.ERROR,
    "warning": _logging.WARNING,
    "notice": _logging.INFO,
    "info": _logging.INFO,
    "debug": _logging.DEBUG,
}


class Logger(LoggerContract):
    """Write framework-shaped messages through Python's logging library.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(
        self,
        name: str,
        *,
        native: _logging.Logger | None = None,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Create a logger for one named channel.

        Args:
            name: Public channel name and native logger name fallback.
            native: Optional native logger configured by ``LogManager``.
            context: Shared context copied onto this logger.
        """
        self._name = name
        self._native = native or _logging.getLogger(name)
        self._context = dict(context or {})

    @property
    def name(self) -> str:
        """Return the configured channel name.

        This declaration defines a documented Titanspan boundary.
        """
        return self._name

    @property
    def handlers(self) -> tuple[_logging.Handler, ...]:
        """Return handlers owned by the native channel logger.

        This declaration defines a documented Titanspan boundary.
        """
        return tuple(self._native.handlers)

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write one message at a named or numeric logging level.

        Args:
            level: Framework level name or Python logging number.
            message: Message converted to text by the native logger.
            context: Per-message values merged over shared context.
        """
        self._write(level, message, context, exc_info=False)

    def emergency(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical emergency message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("emergency", message, context, exc_info=False)

    def alert(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical alert message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("alert", message, context, exc_info=False)

    def critical(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("critical", message, context, exc_info=False)

    def error(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("error", message, context, exc_info=False)

    def warning(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a warning message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("warning", message, context, exc_info=False)

    def notice(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational notice message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("notice", message, context, exc_info=False)

    def info(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("info", message, context, exc_info=False)

    def debug(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a debug message.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("debug", message, context, exc_info=False)

    def exception(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message with active exception information.

        This declaration defines a documented Titanspan boundary.
        """
        self._write("error", message, context, exc_info=True)

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Merge context into every future message.

        Args:
            context: Values shared by subsequent writes.

        Returns:
            This logger for fluent composition.
        """
        self._context.update(context)
        return self

    def without_context(self, *keys: str) -> Self:
        """Remove selected values from shared context.

        Args:
            *keys: Context keys to remove.

        Returns:
            This logger for fluent composition.
        """
        for key in keys:
            self._context.pop(key, None)
        return self

    def get_context(self) -> dict[str, object]:
        """Return a copy of context shared by this logger.

        This declaration defines a documented Titanspan boundary.
        """
        return self._context.copy()

    def flush_context(self) -> Self:
        """Remove all shared context and return this logger.

        This declaration defines a documented Titanspan boundary.
        """
        self._context.clear()
        return self

    def _write(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None,
        *,
        exc_info: bool,
    ) -> None:
        """Merge context and send one message to the native logger.

        This declaration defines a documented Titanspan boundary.
        """
        values = self._context.copy()
        values.update(context or {})
        text = str(message)
        if values:
            rendered = ", ".join(
                f"{key}={value!r}" for key, value in values.items()
            )
            text = f"{text} {{{rendered}}}"

        number = (
            _LEVELS.get(level.lower(), _logging.INFO)
            if isinstance(level, str)
            else level
        )
        self._native.log(number, text, exc_info=exc_info)


__all__ = ["Logger"]
