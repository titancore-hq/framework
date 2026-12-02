"""Compose PostgreSQL database and session resources through the container.

The application scope owns the engine and the request scope owns sessions.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator  # noqa: TC003
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

# The delegated factory resolver evaluates this parameter annotation.
from titancore.config import Repository  # noqa: TC001
from titancore.container import Provider, Scope, provide
from titancore.contracts.database import (
    Database as DatabaseContract,
)
from titancore.contracts.database import (
    DatabaseSession as DatabaseSessionContract,
)
from titancore.database.database import Database

# The provider resolver evaluates this annotation at startup.
from titancore.database.session import DatabaseSession

if TYPE_CHECKING:
    from sqlalchemy.engine import URL


class DatabaseServiceProvider(Provider):
    """Provide PostgreSQL sessions through the application container.

    The provider is opt-in per application, while its SQL and driver
    dependencies are part of Titancore's standard installation.
    """

    def __init__(
        self, url: str | URL | None = None, *, echo: bool = False
    ) -> None:
        """Create the application database resource.

        Args:
            url: PostgreSQL connection URL using Psycopg 3 or no driver.
            echo: Whether SQLAlchemy logs executed SQL statements.
        """
        super().__init__()
        self._url = url
        self._echo = echo
        self.provide_service(
            self.provide_configured_database
            if url is None
            else self.provide_database,
            scope=Scope.APP,
        )
        self.alias_service(Database, DatabaseContract)
        self.alias_service(DatabaseSession, DatabaseSessionContract)

    async def provide_database(self) -> AsyncIterator[Database]:
        """Yield the database engine and dispose it at app shutdown.

        Yields:
            Application-scoped database resource.
        """
        if self._url is None:
            message = "An explicit PostgreSQL URL is required."
            raise ValueError(message)
        async with _database_resource(self._url, self._echo) as database:
            yield database

    async def provide_configured_database(
        self, config: Repository
    ) -> AsyncIterator[Database]:
        """Create the resource from application database configuration.

        Args:
            config: Application-owned configuration.

        Yields:
            PostgreSQL resource selected by database.url.
        """
        async with _database_resource(
            config.string("database.url"),
            config.boolean("database.echo", False),
        ) as database:
            yield database

    @provide(scope=Scope.REQUEST)
    async def provide_session(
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


@asynccontextmanager
async def _database_resource(
    url: str | URL, echo: bool
) -> AsyncGenerator[Database]:
    """Pair engine construction with disposal in its owning scope.

    Args:
        url: PostgreSQL connection URL.
        echo: Whether to emit SQL logging.

    Yields:
        The configured database resource.
    """
    database = Database(url, echo=echo)
    try:
        yield database
    finally:
        await database.dispose()


__all__ = ["DatabaseServiceProvider"]
