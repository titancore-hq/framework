"""Log through the active application's native structlog logger.

Logging context is bound for each execution.
"""

from structlog.stdlib import BoundLogger

from titanspan.container.injection import current_scope


class Log:
    """Record structured events through the active container.

    Keyword arguments become native structured fields.
    """

    @staticmethod
    def native() -> BoundLogger:
        """Resolve the native structured logger.

        Use it to bind additional fields to a local logger.
        """
        return current_scope().native.get_sync(BoundLogger)

    @staticmethod
    def debug(event: str, **fields: object) -> None:
        """Record a debug event.

        Supply additional structured fields as keywords.
        """
        Log.native().debug(event, **fields)

    @staticmethod
    def info(event: str, **fields: object) -> None:
        """Record an informational event.

        Supply additional structured fields as keywords.
        """
        Log.native().info(event, **fields)

    @staticmethod
    def warning(event: str, **fields: object) -> None:
        """Record a warning event.

        Supply additional structured fields as keywords.
        """
        Log.native().warning(event, **fields)

    @staticmethod
    def error(event: str, **fields: object) -> None:
        """Record an error event.

        Supply additional structured fields as keywords.
        """
        Log.native().error(event, **fields)
