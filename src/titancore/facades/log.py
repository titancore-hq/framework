"""Expose the framework-shaped application logging facade.

Resolve the logging manager from the active application scope.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, cast

from titancore.facades.app import App
from titancore.logging.manager import LogManager

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from titancore.logging.logger import Logger


class Log:
    """Provide static access to the current application log manager.

    Resolve the logging manager from the active application scope.
    """

    _manager: ClassVar[LogManager | None] = None

    @classmethod
    def set_manager(cls, manager: LogManager | None) -> None:
        """Set the manager used by subsequent facade calls.

        Args:
            manager: Application-owned manager or ``None`` to clear it.
        """
        cls._manager = manager

    @classmethod
    def manager(cls) -> LogManager:
        """Return the configured manager, creating a console fallback.

        Resolve the manager owned by the active application.
        """
        application = App.current_application()
        if application is not None:
            return cast("LogManager", application.make(LogManager))
        if cls._manager is None:
            cls._manager = LogManager(Path.cwd())
        return cls._manager

    @classmethod
    def clear_manager(cls, manager: LogManager) -> None:
        """Close one application manager and release its facade reference.

        Another application may already own the facade.
        """
        try:
            manager.close()
        finally:
            if cls._manager is manager:
                cls._manager = None

    @classmethod
    def log(
        cls,
        level: str | int,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a message through the configured default channel.

        Args:
            level: Severity name or numeric logging level.
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.manager().log(level, message, context)

    @classmethod
    def channel(cls, name: str | None = None) -> Logger:
        """Return a configured channel through the facade.

        Args:
            name: Name used to select or register the requested item.
        """
        return cls.manager().channel(name)

    @classmethod
    def stack(
        cls,
        channels: Iterable[str],
        name: str | None = None,
    ) -> Logger:
        """Build an on-demand stack through the facade.

        Args:
            channels: Channel names included in the stack.
            name: Name used to select or register the requested item.
        """
        return cls.manager().stack(channels, name)

    @classmethod
    def build(cls, configuration: Mapping[str, object]) -> Logger:
        """Build an on-demand channel through the facade.

        Args:
            configuration: Settings for the channel or manager being configured.
        """
        return cls.manager().build(configuration)

    @classmethod
    def extend(
        cls,
        driver: str,
        factory: Callable[[Mapping[str, object]], object],
    ) -> LogManager:
        """Register a custom driver through the facade.

        Register the custom channel factory with the active manager.
        """
        return cls.manager().extend(driver, factory)

    @classmethod
    def with_context(cls, context: Mapping[str, object]) -> LogManager:
        """Share context with all channels through the facade.

        Args:
            context: Fields included with the message or subsequent records.
        """
        return cls.manager().with_context(context)

    @classmethod
    def without_context(cls, *keys: str) -> LogManager:
        """Remove shared context keys through the facade.

        Subsequent records omit the previously attached context.
        """
        return cls.manager().without_context(*keys)

    @classmethod
    def get_context(cls) -> dict[str, object]:
        """Return shared facade context.

        Returns:
            Context fields visible in the current execution context.
        """
        return cls.manager().get_context()

    @classmethod
    def flush_context(cls) -> LogManager:
        """Clear shared facade context.

        Context is cleared for the current execution context.
        """
        return cls.manager().flush_context()

    @classmethod
    def emergency(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an emergency message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().emergency(message, context)

    @classmethod
    def alert(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an alert message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().alert(message, context)

    @classmethod
    def critical(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a critical message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().critical(message, context)

    @classmethod
    def error(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().error(message, context)

    @classmethod
    def warning(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a warning message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().warning(message, context)

    @classmethod
    def notice(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational notice through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().notice(message, context)

    @classmethod
    def info(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an informational message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().info(message, context)

    @classmethod
    def debug(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write a debug message through the default channel.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().debug(message, context)

    @classmethod
    def exception(
        cls,
        message: object,
        context: Mapping[str, object] | None = None,
    ) -> None:
        """Write an error message with active exception information.

        Args:
            message: Message to write to the configured log destination.
            context: Fields included with the message or subsequent records.
        """
        cls.channel().exception(message, context)

    @classmethod
    def flush(cls) -> None:
        """Flush all facade-managed handlers.

        Buffered output is sent to the configured destinations.
        """
        cls.manager().flush()

    @classmethod
    def close(cls) -> None:
        """Close all facade-managed handlers.

        Channels managed by this service are released during cleanup.
        """
        cls.manager().close()


__all__ = ["Log"]
