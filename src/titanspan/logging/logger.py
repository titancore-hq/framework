"""Provide the small application logger used by logging channels.

Logging implementations use the same severity and context conventions.
"""

from __future__ import annotations

import logging as _logging
from typing import TYPE_CHECKING, Self

from titanspan.contracts.logging import Logger as LoggerContract
from titanspan.logging.context import LogContext
from titanspan.logging.levels import LEVELS

if TYPE_CHECKING:
    from collections.abc import Mapping


class Logger(LoggerContract):
    """Write framework-shaped messages through Python's logging library.

    Logging implementations use the same severity and context conventions.
    """

    def __init__(
        self,
        name: str,
        *,
        native: _logging.Logger | None = None,
        context: Mapping[str, object] | None = None,
        shared_context: LogContext | None = None,
    ) -> None:
        """Create a logger for one named channel.

        Args:
            name: Public channel name and native logger name fallback.
            native: Optional native logger configured by ``LogManager``.
            context: Initial values for this logger in the current context.
            shared_context: Optional context supplied by the channel manager.
        """
        self._name = name
        self._native = native or _logging.getLogger(name)
        self._context = LogContext()
        self._shared_context = shared_context
        self._context.update(context or {})

    @property
    def name(self) -> str:
        """Return the configured channel name.

        Returns:
            Name assigned to the underlying logger.
        """
        return self._name

    @property
    def handlers(self) -> tuple[_logging.Handler, ...]:
        """Return handlers owned by the native channel logger.

        Returns:
            Handlers attached to the underlying logger.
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

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        self._write("emergency", message, context, exc_info=False)

    def alert(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical alert message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        self._write("alert", message, context, exc_info=False)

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
        self._write("critical", message, context, exc_info=False)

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
        self._write("error", message, context, exc_info=False)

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
        self._write("warning", message, context, exc_info=False)

    def notice(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational notice message.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        self._write("notice", message, context, exc_info=False)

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
        self._write("info", message, context, exc_info=False)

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
        self._write("debug", message, context, exc_info=False)

    def exception(
        self,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message with active exception information.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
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
        self._context.remove(keys)
        return self

    def get_context(self) -> dict[str, object]:
        """Return a copy of context shared by this logger.

        Returns:
            Context fields visible in the current execution context.
        """
        shared = (
            {} if self._shared_context is None else self._shared_context.get()
        )
        return shared | self._context.get()

    def flush_context(self) -> Self:
        """Remove all shared context and return this logger.

        Context is cleared for the current execution context.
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

        Args:
            exc_info: Whether to attach the active exception traceback.
            level: Severity name or numeric logging level.
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        values = self.get_context()
        values.update(context or {})
        text = str(message)
        if values:
            rendered = ", ".join(
                f"{key}={value!r}" for key, value in values.items()
            )
            text = f"{text} {{{rendered}}}"

        number = (
            LEVELS.get(level.lower(), _logging.INFO)
            if isinstance(level, str)
            else level
        )
        self._native.log(number, text, exc_info=exc_info)


__all__ = ["Logger"]
