"""Expose the active database manager facade.

Database sessions remain explicit async units of work backed by SQLAlchemy.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from alembic.config import Config

    from titanspan.contracts.database import Database, DatabaseSession


class DB:
    """Provide framework-shaped access to the active database adapter.

    The facade never owns sessions; ``Database`` owns transaction lifecycle.
    """

    _database: ClassVar[Database | None] = None

    @classmethod
    def set_database(cls, database: Database | None) -> None:
        """Set or clear the database used by facade calls.

        Args:
            database: Application-owned database adapter, or ``None``.
        """
        cls._database = database

    @classmethod
    def database(cls) -> Database:
        """Return the active database adapter.

        Returns:
            The configured database adapter.

        Raises:
            RuntimeError: If no database provider is active.
        """
        if cls._database is None:
            message = "The DB facade has no active database."
            raise RuntimeError(message)
        return cls._database

    @classmethod
    def session(cls) -> AbstractAsyncContextManager[DatabaseSession]:
        """Open one explicit database unit of work.

        Returns:
            An async context manager that commits or rolls back the session.
        """
        return cls.database().session()

    @classmethod
    def connection(cls) -> AbstractAsyncContextManager[DatabaseSession]:
        """Alias ``session`` using framework's connection terminology.

        Returns:
            An async context manager for one database unit of work.
        """
        return cls.session()

    @classmethod
    def migration_config(
        cls,
        *,
        script_location: str | Path,
    ) -> Config:
        """Create an Alembic config for the active database.

        Args:
            script_location: Existing Alembic script directory.

        Returns:
            Alembic configuration populated from the database adapter.
        """
        return cls.database().migration_config(
            script_location=script_location,
        )

    @classmethod
    async def dispose(cls) -> None:
        """Dispose the active database adapter.

        The adapter remains the owner of engine and pool cleanup.
        """
        await cls.database().dispose()


__all__ = ["DB"]
