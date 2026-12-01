"""Compose PostgreSQL database and session resources through the container.

The application scope owns the engine and the request scope owns sessions.
"""

from __future__ import annotations

from collections.abc import AsyncIterator  # noqa: TC003
from typing import TYPE_CHECKING

from titanspan.container import Provider, Scope, provide
from titanspan.contracts.database import (
    Database as DatabaseContract,
)
from titanspan.contracts.database import (
    DatabaseSession as DatabaseSessionContract,
)
from titanspan.database.database import Database

# The provider resolver evaluates this annotation at startup.
from titanspan.database.session import DatabaseSession

if TYPE_CHECKING:
    from sqlalchemy.engine import URL


class DatabaseServiceProvider(Provider):
    """Provide PostgreSQL sessions through the application container.

    The provider is opt-in per application, while its SQL and driver
    dependencies are part of Titanspan's standard installation.
    """

    def __init__(self, url: str | URL, *, echo: bool = False) -> None:
        """Create the application database resource.

        Args:
            url: PostgreSQL connection URL using Psycopg 3 or no driver.
            echo: Whether SQLAlchemy logs executed SQL statements.
        """
        super().__init__()
        self._database = Database(url, echo=echo)
        self.alias_service(Database, DatabaseContract)
        self.alias_service(DatabaseSession, DatabaseSessionContract)

    @provide(scope=Scope.APP)
    async def database(self) -> AsyncIterator[Database]:
        """Yield the database engine and dispose it at app shutdown.

        Yields:
            Application-scoped database resource.
        """
        try:
            yield self._database
        finally:
            await self._database.dispose()

    @provide(scope=Scope.REQUEST)
    async def session(
        self,
        database: Database,
    ) -> AsyncIterator[DatabaseSession]:
        """Yield one transaction-scoped session for an ASGI request.

        Args:
            database: Application-scoped PostgreSQL engine.

        Yields:
            Request-scoped fluent database session.
        """
        async with database.session() as session:
            yield session


__all__ = ["DatabaseServiceProvider"]
