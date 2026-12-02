"""Register the configured logging manager and exception handler.

Logging setup runs after application configuration is available.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from titancore.contracts.foundation import (
    ExceptionHandler as ExceptionHandlerContract,
)
from titancore.contracts.logging import Logger as LoggerContract
from titancore.contracts.logging import LogManager as LogManagerContract
from titancore.facades import Log
from titancore.foundation.exception_handler import ExceptionHandler
from titancore.logging import Logger, LogManager

if TYPE_CHECKING:
    from titancore.config import Repository
    from titancore.contracts import Application


class LoadLogging:
    """Create application-scoped logging services during bootstrap.

    Logging setup runs after application configuration is available.
    """

    def bootstrap(self, app: Application) -> None:
        """Register the log manager, logger, and exception handler.

        Args:
            app: Application whose configuration and root are available.
        """
        config = cast("Repository", app["config"])
        values = config.get("logging", {})
        logging_config: Mapping[str, object] = {}
        if isinstance(values, Mapping):
            logging_config = cast("Mapping[str, object]", values)
        manager = LogManager(app.base_path, logging_config)
        logger = manager.channel()
        handler = ExceptionHandler(manager.channel)

        app.instance(LogManager, manager)
        app.alias(LogManager, "log")
        app.alias(LogManager, LogManagerContract)
        app.instance(Logger, logger)
        app.alias(Logger, "logger")
        app.alias(Logger, LoggerContract)
        app.instance(ExceptionHandler, handler)
        app.alias(ExceptionHandler, "exception_handler")
        app.alias(ExceptionHandler, ExceptionHandlerContract)
        app.terminating(lambda _application: Log.clear_manager(manager))
        Log.set_manager(manager)


__all__ = ["LoadLogging"]
