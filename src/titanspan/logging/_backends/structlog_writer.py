"""Adapt Structlog calls to the configured Titanspan writer contract.

The proxy keeps native Structlog access on the same redacted channel.
"""

from collections.abc import Mapping

from structlog import wrap_logger
from structlog.contextvars import merge_contextvars
from structlog.stdlib import BoundLogger
from structlog.typing import EventDict, WrappedLogger

from titanspan.contracts.logging import LogWriter
from titanspan.logging.level import from_python_level

_STRUCTLOG_EVENT_ERROR = "Structlog events require text and named fields."
_STRUCTLOG_TEXT_ERROR = "Structlog events must be text."


class _WriterProxy:
    """Translate Structlog method calls into native structured writes.

    The proxy owns no handlers, manager, or output destination.
    """

    def __init__(self, writer: LogWriter) -> None:
        """Retain the application-owned writer for every wrapped call.

        Args:
            writer: Configured default channel selected by the manager.
        """
        self._writer = writer

    def log(
        self,
        level: int,
        event: object,
        *args: object,
        **fields: object,
    ) -> None:
        """Map standard-library severity into a native log level.

        Args:
            level: Python logging severity number.
            event: Structured event message.
            *args: Unused positional formatting arguments.
            **fields: Structured event fields.

        Raises:
            TypeError: If the message is not text or extra args are supplied.
        """
        if not isinstance(event, str) or args:
            raise TypeError(_STRUCTLOG_EVENT_ERROR)
        native_level = from_python_level(level)
        self._writer.log(native_level.value, event, fields)

    def emergency(self, event: object, **fields: object) -> None:
        """Write an emergency event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("emergency", event, fields)

    def alert(self, event: object, **fields: object) -> None:
        """Write an alert event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("alert", event, fields)

    def critical(self, event: object, **fields: object) -> None:
        """Write a critical event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("critical", event, fields)

    def error(self, event: object, **fields: object) -> None:
        """Write an error event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("error", event, fields)

    def warning(self, event: object, **fields: object) -> None:
        """Write a warning event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("warning", event, fields)

    def notice(self, event: object, **fields: object) -> None:
        """Write a notice event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("notice", event, fields)

    def info(self, event: object, **fields: object) -> None:
        """Write an informational event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("info", event, fields)

    def debug(self, event: object, **fields: object) -> None:
        """Write a debug event through the configured channel.

        Args:
            event: Human-readable event text.
            **fields: Structured event fields.
        """
        self._write("debug", event, fields)

    def exception(self, event: object, **fields: object) -> None:
        """Write exception details using the native safe formatter.

        Args:
            event: Human-readable event text.
            **fields: Structured fields with an optional exception.
        """
        if not isinstance(event, str):
            raise TypeError(_STRUCTLOG_TEXT_ERROR)
        self._writer.exception(event, fields)

    def _write(
        self,
        level: str,
        event: object,
        fields: Mapping[str, object],
    ) -> None:
        """Validate and forward one convenience-method event.

        Args:
            level: Native severity name.
            event: Event message supplied by Structlog.
            fields: Structured event values.

        Raises:
            TypeError: If the event is not text.
        """
        if not isinstance(event, str):
            raise TypeError(_STRUCTLOG_TEXT_ERROR)
        self._writer.log(level, event, fields)

    _writer: LogWriter


def native_logger(writer: LogWriter) -> BoundLogger:
    """Create a native Structlog wrapper over one configured writer.

    Args:
        writer: Default application channel with configured redaction.

    Returns:
        Structlog's native bound logger backed by the same channel.
    """
    return wrap_logger(
        _WriterProxy(writer),
        wrapper_class=BoundLogger,
        processors=[merge_contextvars, _forward_event],
    )


def _forward_event(
    _logger: WrappedLogger,
    _method_name: str,
    event_dict: EventDict,
) -> tuple[tuple[str], dict[str, object]]:
    """Keep Structlog context while forwarding raw text and safe fields.

    Args:
        _logger: Native proxy supplied by Structlog.
        _method_name: Logger method selected by the caller.
        event_dict: Bound context and fields merged by Structlog processors.

    Returns:
        The raw event and structured values for the Titanspan writer.

    Raises:
        TypeError: If the event is not text.
    """
    event = event_dict.pop("event", None)
    if not isinstance(event, str):
        raise TypeError(_STRUCTLOG_TEXT_ERROR)
    fields: dict[str, object] = dict(event_dict)
    return (event,), fields


__all__ = ["native_logger"]
