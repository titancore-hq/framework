"""Adapt asynchronous maintenance to native Alembic commands.

No independent migration ledger or execution engine is introduced.
"""

from asyncio import to_thread
from pathlib import Path

from alembic import command
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from titancore.database.database import Database
from titancore.database.migrations.batch_repository import BatchRepository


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
        self._config.attributes["titancore_batches"] = True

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

    async def rollback_batch(self) -> None:
        """Reverse the last successful linear revision invocation atomically.

        Native branched histories require an explicit rollback target.
        """
        await to_thread(self._rollback_batch)

    def _rollback_batch(self) -> None:
        """Traverse native revisions and invocation metadata atomically.

        The environment borrows this connection for downgrade execution.
        """
        engine = create_engine(
            self._config.get_main_option("sqlalchemy.url") or "",
            poolclass=NullPool,
        )
        try:
            with engine.begin() as connection:
                repository = BatchRepository(connection)
                selected = repository.latest()
                if not selected:
                    return
                heads = MigrationContext.configure(
                    connection
                ).get_current_heads()
                if len(heads) != 1:
                    message = "Batch rollback requires a linear native history."
                    raise ValueError(message)
                scripts = ScriptDirectory.from_config(self._config)
                revisions = list(scripts.iterate_revisions(heads, "base"))
                count = len(selected)
                if {item.revision for item in revisions[:count]} != set(
                    selected
                ):
                    message = "Batch rollback requires a linear native history."
                    raise ValueError(message)
                target = revisions[count - 1].down_revision
                if target is not None and not isinstance(target, str):
                    message = "Use explicit rollback for branched revisions."
                    raise ValueError(message)
                self._config.attributes["connection"] = connection
                try:
                    command.downgrade(self._config, target or "base")
                finally:
                    self._config.attributes.pop("connection", None)
        finally:
            engine.dispose()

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
