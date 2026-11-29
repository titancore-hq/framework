"""Configure an application logger using structlog and standard logging.

The host controls handlers, destinations, and severity thresholds.
"""

import logging

from structlog import processors, wrap_logger
from structlog.contextvars import merge_contextvars
from structlog.dev import ConsoleRenderer
from structlog.stdlib import BoundLogger


def application_logger(*, json_logs: bool) -> BoundLogger:
    """Create a structured logger without mutating process configuration.

    Args:
        json_logs: Render JSON rather than development-friendly output.

    Returns:
        Structlog's standard logging wrapper.
    """
    renderer = processors.JSONRenderer() if json_logs else ConsoleRenderer()
    return wrap_logger(
        logging.getLogger("titanspan"),
        processors=[merge_contextvars, processors.add_log_level, renderer],
        wrapper_class=BoundLogger,
    )
