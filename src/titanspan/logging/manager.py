"""Provide configured logging channels over Python's standard library.

This declaration defines a documented Titanspan boundary.
"""

from __future__ import annotations

import logging as _logging
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Self, cast

from titanspan.contracts.logging import LogManager as LogManagerContract
from titanspan.logging.logger import Logger

_DEFAULT_CONFIGURATION: dict[str, object] = {
    "default": "console",
    "channels": {"console": {"driver": "console"}},
}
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


class LogManager(LogManagerContract):
    """Manage named channels and shared context for one application.

    This declaration defines a documented Titanspan boundary.
    """

    def __init__(
        self,
        base_path: str | Path,
        configuration: Mapping[str, object] | None = None,
    ) -> None:
        """Create a channel manager rooted at the application path.

        Args:
            base_path: Trusted application root used by relative file paths.
            configuration: framework-shaped logging configuration mapping.
        """
        self._base_path = Path(base_path)
        values = dict(_DEFAULT_CONFIGURATION)
        values.update(configuration or {})
        self._configuration = values
        self._default = str(values.get("default", "console"))
        self._channels = self._channel_configuration(values.get("channels"))
        self._factories: dict[
            str,
            Callable[[Mapping[str, object]], object],
        ] = {}
        self._loggers: dict[str, Logger] = {}
        self._owned_handlers: list[_logging.Handler] = []
        self._context: dict[str, object] = {}
        self._building: set[str] = set()
        self._closed = False

    @property
    def configuration(self) -> dict[str, object]:
        """Return a shallow copy of the configured logging values.

        This declaration defines a documented Titanspan boundary.
        """
        return self._configuration.copy()

    def channel(self, name: str | None = None) -> Logger:
        """Return one configured channel, resolving the default when absent.

        Args:
            name: Channel name or ``None`` for the configured default.

        Returns:
            A cached logger for the requested channel.

        Raises:
            RuntimeError: If this manager has already been closed.
            ValueError: If the channel is not configured.
        """
        self._ensure_open()
        channel_name = self._default if name is None else name
        cached = self._loggers.get(channel_name)
        if cached is not None:
            return cached

        configuration = self._channels.get(channel_name)
        if configuration is None:
            message = f"Log channel '{channel_name}' is not defined."
            raise ValueError(message)

        if channel_name in self._building:
            message = f"Log channel '{channel_name}' contains a cycle."
            raise ValueError(message)

        self._building.add(channel_name)
        try:
            logger = self._build_channel(channel_name, configuration)
        finally:
            self._building.remove(channel_name)
        self._loggers[channel_name] = logger
        return logger

    def log(
        self,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message through the configured default channel.

        This declaration defines a documented Titanspan boundary.
        """
        self.channel().log(level, message, context)

    def driver(self, name: str | None = None) -> Logger:
        """Return a channel using framework's driver alias.

        This declaration defines a documented Titanspan boundary.
        """
        return self.channel(name)

    def stack(
        self,
        channels: Iterable[str],
        name: str | None = None,
    ) -> Logger:
        """Build an on-demand logger that writes to several channels.

        Args:
            channels: Configured channel names included in the stack.
            name: Optional public name for the resulting logger.

        Returns:
            A logger with the handlers from each selected channel.
        """
        self._ensure_open()
        selected = tuple(channels)
        logger_name = name or f"stack-{len(self._loggers)}"
        native = self._native_logger(logger_name, _logging.DEBUG)
        handlers = {
            id(handler): handler
            for channel in selected
            for handler in self.channel(channel).handlers
        }
        for handler in handlers.values():
            native.addHandler(handler)
        return Logger(logger_name, native=native, context=self._context)

    def build(self, configuration: Mapping[str, object]) -> Logger:
        """Build an on-demand logger from one channel configuration.

        This declaration defines a documented Titanspan boundary.
        """
        self._ensure_open()
        name = f"on-demand-{len(self._loggers)}"
        return self._build_channel(name, dict(configuration))

    def extend(
        self,
        driver: str,
        factory: Callable[[Mapping[str, object]], object],
    ) -> Self:
        """Register a custom handler factory and return this manager.

        Args:
            driver: Driver name selected by a channel configuration.
            factory: Callable returning a standard logging handler.

        Returns:
            This manager for fluent composition.
        """
        self._ensure_open()
        self._factories[driver] = factory
        return self

    def get_default_channel(self) -> str:
        """Return the configured default channel name.

        This declaration defines a documented Titanspan boundary.
        """
        return self._default

    def set_default_channel(self, name: str) -> Self:
        """Select a different default channel for future writes.

        This declaration defines a documented Titanspan boundary.
        """
        self._ensure_open()
        self.channel(name)
        self._default = name
        return self

    def with_context(self, context: Mapping[str, object]) -> Self:
        """Merge context shared by every cached and future channel.

        This declaration defines a documented Titanspan boundary.
        """
        self._ensure_open()
        self._context.update(context)
        for logger in self._loggers.values():
            logger.with_context(context)
        return self

    def without_context(self, *keys: str) -> Self:
        """Remove selected values from every channel's shared context.

        This declaration defines a documented Titanspan boundary.
        """
        self._ensure_open()
        for key in keys:
            self._context.pop(key, None)
        for logger in self._loggers.values():
            logger.without_context(*keys)
        return self

    def get_context(self) -> dict[str, object]:
        """Return a copy of manager-wide shared context.

        This declaration defines a documented Titanspan boundary.
        """
        return self._context.copy()

    def flush_context(self) -> Self:
        """Clear manager-wide context and every cached channel context.

        This declaration defines a documented Titanspan boundary.
        """
        self._ensure_open()
        self._context.clear()
        for logger in self._loggers.values():
            logger.flush_context()
        return self

    def flush(self) -> None:
        """Flush every distinct handler owned by this manager.

        This declaration defines a documented Titanspan boundary.
        """
        for handler in self._handlers():
            handler.flush()

    def close(self) -> None:
        """Flush and close every distinct handler exactly once.

        This declaration defines a documented Titanspan boundary.
        """
        if self._closed:
            return
        self.flush()
        for handler in self._handlers():
            handler.close()
        self._closed = True

    async def aclose(self) -> None:
        """Close logging handlers through an async application lifecycle.

        This declaration defines a documented Titanspan boundary.
        """
        self.close()

    def __getattr__(self, name: str) -> Callable[..., None]:
        """Forward standard level methods to the default channel.

        This declaration defines a documented Titanspan boundary.
        """
        if name in _LEVELS or name == "exception":
            return cast("Callable[..., None]", getattr(self.channel(), name))
        message = f"{type(self).__name__!s} has no attribute {name!r}."
        raise AttributeError(message)

    def _build_channel(
        self,
        name: str,
        configuration: Mapping[str, object],
    ) -> Logger:
        """Build one logger and attach the configured native handlers.

        This declaration defines a documented Titanspan boundary.
        """
        driver = str(configuration.get("driver", "console"))
        native = self._native_logger(name, self._level(configuration))
        if driver == "stack":
            channels = configuration.get("channels", ())
            if isinstance(channels, str) or not isinstance(channels, Iterable):
                message = "A stack channel requires an iterable of names."
                raise TypeError(message)
            channel_names = cast("Iterable[object]", channels)
            for channel in channel_names:
                if not isinstance(channel, str):
                    message = "Stack channel names must be strings."
                    raise TypeError(message)
                for handler in self.channel(channel).handlers:
                    native.addHandler(handler)
        else:
            handler = self._handler(driver, configuration)
            self._owned_handlers.append(handler)
            native.addHandler(handler)
        return Logger(name, native=native, context=self._context)

    def _handler(
        self,
        driver: str,
        configuration: Mapping[str, object],
    ) -> _logging.Handler:
        """Create one standard or custom handler for a channel.

        This declaration defines a documented Titanspan boundary.
        """
        factory = self._factories.get(driver)
        if factory is not None:
            value = factory(configuration)
            if not isinstance(value, _logging.Handler):
                message = f"Log driver '{driver}' must return a handler."
                raise TypeError(message)
            return value

        if driver == "console":
            handler = _logging.StreamHandler()
        elif driver == "single":
            path = configuration.get(
                "path",
                self._base_path / "storage" / "logs" / "framework.log",
            )
            log_path = Path(cast("str | Path", path))
            if not log_path.is_absolute():
                log_path = self._base_path / log_path
            log_path.parent.mkdir(parents=True, exist_ok=True)
            handler = _logging.FileHandler(log_path, encoding="utf-8")
        else:
            message = f"Log driver '{driver}' is not supported."
            raise ValueError(message)

        handler.setLevel(self._level(configuration))
        handler.setFormatter(
            _logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s: %(message)s"
            )
        )
        return handler

    def _native_logger(self, name: str, level: int) -> _logging.Logger:
        """Create an isolated native logger for one application channel.

        This declaration defines a documented Titanspan boundary.
        """
        # Application-owned channels must bypass the global logger registry.
        native = _logging.Logger(  # noqa: LOG001
            f"titanspan.{id(self)}.{name}",
            level,
        )
        native.propagate = False
        return native

    def _handlers(self) -> tuple[_logging.Handler, ...]:
        """Return distinct handlers from all cached channels.

        This declaration defines a documented Titanspan boundary.
        """
        handlers = {id(handler): handler for handler in self._owned_handlers}
        return tuple(handlers.values())

    @staticmethod
    def _channel_configuration(
        value: object,
    ) -> dict[str, Mapping[str, object]]:
        """Validate and copy the configured channel mappings.

        This declaration defines a documented Titanspan boundary.
        """
        if not isinstance(value, Mapping):
            return {"console": {"driver": "console"}}
        channels: dict[str, Mapping[str, object]] = {}
        entries = cast("Mapping[object, object]", value)
        for name, configuration in entries.items():
            if not isinstance(name, str) or not isinstance(
                configuration, Mapping
            ):
                message = "Log channels must map names to mappings."
                raise TypeError(message)
            typed = cast("Mapping[str, object]", configuration)
            channels[name] = dict(typed)
        return channels

    @staticmethod
    def _level(configuration: Mapping[str, object]) -> int:
        """Convert a channel level name or number to a logging level.

        This declaration defines a documented Titanspan boundary.
        """
        level = configuration.get("level", "debug")
        if isinstance(level, int):
            return level
        if isinstance(level, str):
            return _LEVELS.get(level.lower(), _logging.DEBUG)
        message = "Log channel levels must be strings or integers."
        raise TypeError(message)

    def _ensure_open(self) -> None:
        """Reject channel mutation after manager shutdown.

        This declaration defines a documented Titanspan boundary.
        """
        if self._closed:
            message = "The logging manager is closed."
            raise RuntimeError(message)


__all__ = ["LogManager"]
