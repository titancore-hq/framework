"""Register one application-scoped native logging manager with Dishka.

Foundation calls the provider's shutdown hook before closing the graph.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from structlog.stdlib import BoundLogger

# Dishka evaluates contract keys and factory annotations at runtime.
from titanspan.contracts.config import ConfigRepository  # noqa: TC001
from titanspan.contracts.foundation import ApplicationPaths  # noqa: TC001
from titanspan.contracts.logging import LoggingManager, LogWriter
from titanspan.foundation.service_provider import ServiceProvider
from titanspan.logging._backends.structlog_writer import native_logger
from titanspan.logging.configuration import LoggingConfiguration
from titanspan.logging.exceptions import LogConfigurationError
from titanspan.logging.manager import LogManager

if TYPE_CHECKING:
    from titanspan.container import Container
    from titanspan.contracts.logging import LogCustomizer
    from titanspan.logging.logger import Logger

_INVALID_CONFIGURATION_ERROR = "The logging configuration must be a mapping."


class LoggingServiceProvider(ServiceProvider):
    """Compose the logging manager and logger views for one application.

    Dishka owns resolution while Foundation invokes asynchronous cleanup.
    """

    def __init__(
        self,
        app: Container | None = None,
        configuration: LoggingConfiguration
        | Mapping[str, object]
        | None = None,
        *,
        customizers: Mapping[str, LogCustomizer[Logger]] | None = None,
    ) -> None:
        """Retain optional configuration and trusted channel hooks.

        Args:
            app: Owning Foundation application, when already available.
            configuration: Optional final logging configuration.
            customizers: Application-owned channel initialization hooks.
        """
        super().__init__(app)
        self._configuration = configuration
        self._customizers = dict(customizers or {})
        self._manager: LogManager | None = None

    def register(self) -> None:
        """Register manager and native logger views in the shared graph.

        Dishka constructs the manager synchronously so the ordinary
        synchronous ``Log.info`` facade can resolve it without a second
        service registry. Foundation owns asynchronous resource cleanup.
        """
        self.app.singleton(LogManager, self._create_manager)
        self.app.alias(LogManager, LoggingManager)
        self.app.bind(LogWriter, self._default_writer)
        self.app.singleton(BoundLogger, self._native_logger)

    def _create_manager(
        self,
        repository: ConfigRepository,
        paths: ApplicationPaths,
    ) -> LogManager:
        """Create the validated manager from canonical application settings.

        Args:
            repository: Canonical application configuration repository.
            paths: Trusted root selected by Foundation.

        Returns:
            The one manager owned by this application's Dishka graph.
        """
        configuration: object = self._configuration
        if configuration is None:
            configuration = repository.get("logging")
            json_logs = repository.get("json_logs", False) is True
            if configuration in (None, {}) and json_logs:
                configuration = {
                    "channels": {
                        "default": {
                            "driver": "console",
                            "formatter": "json",
                        },
                    },
                }
        if configuration is not None and not isinstance(
            configuration,
            (LoggingConfiguration, Mapping),
        ):
            raise LogConfigurationError(_INVALID_CONFIGURATION_ERROR)
        normalized = (
            cast("Mapping[str, object]", configuration)
            if isinstance(configuration, Mapping)
            else configuration
        )
        manager = LogManager(
            LoggingConfiguration.from_value(
                normalized,
                base_path=paths.base_path,
            ),
            customizers=self._customizers,
        )
        self._manager = manager
        return manager

    def _default_writer(self, manager: LogManager) -> LogWriter:
        """Return the manager's application-owned default channel.

        Args:
            manager: Application-owned logging manager.

        Returns:
            The channel used by default facade calls.
        """
        return manager.channel()

    def _native_logger(self, writer: LogWriter) -> BoundLogger:
        """Adapt the safe native writer to Structlog's public logger type.

        Args:
            writer: Default Titanspan logger with redaction and delivery.

        Returns:
            A Structlog logger that delegates to the same channel.
        """
        return native_logger(writer)

    async def shutdown(self) -> None:
        """Close initialized logging resources before Dishka shuts down.

        The manager stays lazy until logging is used. Its async close method
        moves blocking handler cleanup to AnyIO's worker pool.
        """
        if self._manager is not None:
            await self._manager.aclose()

    _configuration: LoggingConfiguration | Mapping[str, object] | None
    _customizers: dict[str, LogCustomizer[Logger]]
    _manager: LogManager | None


__all__ = ["LoggingServiceProvider"]
