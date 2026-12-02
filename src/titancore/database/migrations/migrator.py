"""Adapt asynchronous maintenance to native Alembic commands.

No independent migration ledger or execution engine is introduced.
"""

from asyncio import to_thread
from pathlib import Path

from alembic import command
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from titancore.database.database import Database


class Migrator:
    """Execute revisions with the database's existing migration configuration.

    Blocking Alembic and engine work runs outside the application event loop.
    """

    def __init__(self, database: Database, path: str | Path) -> None:
        """Select application revisions and the canonical database URL.

        Args:
            database: Framework PostgreSQL lifecycle owner.
            path: Application Alembic script directory.
        """
        self._config = database.migration_config(script_location=path)

    async def migrate(self, revision: str = "head") -> None:
        """Upgrade using Alembic's native revision semantics.

        Args:
            revision: Native Alembic target revision.
        """
        await to_thread(command.upgrade, self._config, revision)

    async def rollback(self, steps: int = 1) -> None:
        """Roll back an explicit number of native revision steps.

        Args:
            steps: Positive number of revisions to reverse.
        """
        if steps < 1:
            message = "Rollback steps must be positive."
            raise ValueError(message)
        await to_thread(command.downgrade, self._config, f"-{steps}")

    async def status(self) -> tuple[str, ...]:
        """Read applied native revision heads without changing schema state.

        Returns:
            Currently applied Alembic revision identifiers.
        """
        return await to_thread(self._status)

    def _status(self) -> tuple[str, ...]:
        """Read revision metadata through a short-lived native connection.

        Returns:
            Native revision heads.
        """
        engine = create_engine(
            self._config.get_main_option("sqlalchemy.url") or "",
            poolclass=NullPool,
        )
        try:
            with engine.connect() as connection:
                return MigrationContext.configure(
                    connection
                ).get_current_heads()
        finally:
            engine.dispose()


__all__ = ["Migrator"]
