"""Expose the active database manager facade.

Database sessions remain explicit async units of work backed by SQLAlchemy.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, ClassVar

from titancore.contracts.database import Database
from titancore.facades.app import App

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from titancore.contracts.database import DatabaseSession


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
    async def database(cls) -> Database:
        """Resolve the resource owned by the selected application.

        A standalone caller can supply an explicit resource.
        """
        application = App.scoped_application()
        if application is None and cls._database is not None:
            return cls._database
        application = application or App.current_application()
        if application is None or not application.bound(Database):
            message = "The DB facade has no active database."
            raise RuntimeError(message)
        return await application.get(Database)

    @classmethod
    @asynccontextmanager
    async def session(cls) -> AsyncGenerator[DatabaseSession, None]:
        """Open one explicit database unit of work.

        Returns:
            An async context manager that commits or rolls back the session.
        """
        database = await cls.database()
        async with database.session() as session:
            yield session

    @classmethod
    async def dispose(cls) -> None:
        """Dispose the active database adapter.

        The adapter remains the owner of engine and pool cleanup.
        """
        await (await cls.database()).dispose()


__all__ = ["DB"]
