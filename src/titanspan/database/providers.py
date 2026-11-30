"""Compose PostgreSQL database and session resources through Dishka.

Dishka owns application and request scopes and finalizes their resources.
"""

from collections.abc import AsyncIterator

from dishka import Provider, Scope

from titanspan.database.session import Database, DatabaseSession
from titanspan.dependencies import provide


class DatabaseProvider(Provider):
    """Provide PostgreSQL sessions through the application's Dishka graph.

    The provider is opt-in per application, while its SQL and driver
    dependencies are part of Titanspan's standard installation.
    """

    def __init__(self, url: str, *, echo: bool = False) -> None:
        """Create the application database resource.

        Args:
            url: PostgreSQL connection URL using Psycopg 3 or no driver.
            echo: Whether SQLAlchemy logs executed SQL statements.
        """
        super().__init__()
        self._database = Database(url, echo=echo)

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


__all__ = ["DatabaseProvider"]
