"""Compose PostgreSQL sessions with Dishka.

SQLAlchemy owns connections and transactions.
"""

from collections.abc import AsyncIterator

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from titanspan.container import Provider, Scope, provide


class DatabaseProvider(Provider):
    """Provide native connections and request-scoped database sessions.

    Applications supply URLs from their validated settings.
    """

    def __init__(self, database_url: str) -> None:
        """Record the PostgreSQL and Redis connection settings.

        Args:
            database_url: SQLAlchemy URL with the asyncpg driver.

        Raises:
            ValueError: If a URL does not select the supported infrastructure.
        """
        super().__init__()
        self._database_url = make_url(database_url)
        if self._database_url.drivername != "postgresql+asyncpg":
            message = "The database URL must use postgresql+asyncpg."
            raise ValueError(message)

    @provide(scope=Scope.APP)
    async def engine(self) -> AsyncIterator[AsyncEngine]:
        """Create and dispose the shared SQLAlchemy engine.

        Yields:
            The native engine and its connection pool.
        """
        engine = create_async_engine(self._database_url, pool_pre_ping=True)
        try:
            yield engine
        finally:
            await engine.dispose()

    @provide(scope=Scope.APP)
    def session_factory(
        self,
        engine: AsyncEngine,
    ) -> async_sessionmaker[AsyncSession]:
        """Create the shared factory for isolated database sessions.

        Args:
            engine: Application-owned SQLAlchemy engine.

        Returns:
            The native SQLAlchemy session factory.
        """
        return async_sessionmaker(engine, expire_on_commit=False)

    @provide(scope=Scope.REQUEST)
    async def session(
        self,
        factory: async_sessionmaker[AsyncSession],
    ) -> AsyncIterator[AsyncSession]:
        """Open a native database session for one request.

        Args:
            factory: Application-owned SQLAlchemy session factory.

        Yields:
            The request session. The caller controls transactions.
        """
        async with factory() as session:
            yield session
