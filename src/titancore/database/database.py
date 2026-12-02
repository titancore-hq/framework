"""Own the PostgreSQL engine and transaction context.

SQLAlchemy owns connection pooling while Psycopg 3 and pgvector provide the
driver and vector codecs. Session operations live in ``session.py``.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from alembic.config import Config

# pgvector-python exposes its async adapter without Pyright stubs.
from pgvector.psycopg import (  # pyright: ignore[reportMissingTypeStubs]
    register_vector_async,  # pyright: ignore[reportUnknownVariableType]
)
from sqlalchemy import event, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from titancore.database.model import Model
from titancore.database.session import DatabaseSession

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from pathlib import Path

    from psycopg import AsyncConnection
    from sqlalchemy.engine import URL
    from sqlalchemy.engine.interfaces import AdaptedConnection
    from sqlalchemy.pool import ConnectionPoolEntry

from titancore.contracts.database import Database as DatabaseContract


class Database(DatabaseContract):
    """Manage one async PostgreSQL engine and its unit-of-work sessions.

    Connections are opened lazily by SQLAlchemy. A session context commits on
    success and rolls back on errors before closing the session.
    """

    def __init__(self, url: str | URL, *, echo: bool = False) -> None:
        """Create an engine without opening a database connection.

        Args:
            url: PostgreSQL connection URL, optionally using Psycopg 3.
            echo: Whether SQLAlchemy logs executed SQL statements.

        Raises:
            ValueError: If the URL does not select PostgreSQL with Psycopg 3.
        """
        self._url = self._normalize_url(url)
        self._engine: AsyncEngine = create_async_engine(
            self._url,
            echo=echo,
        )
        self._sessions = async_sessionmaker(
            self._engine,
            expire_on_commit=False,
        )
        self._disposed = False
        event.listen(
            self._engine.sync_engine,
            "connect",
            self._register_vector_types,
        )

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[DatabaseSession, None]:
        """Open one session and commit or roll back its unit of work.

        Yields:
            A fluent session facade backed by SQLAlchemy's AsyncSession.

        Raises:
            RuntimeError: If the engine has already been disposed.
        """
        if self._disposed:
            message = "The database engine has been disposed."
            raise RuntimeError(message)

        async with self._sessions() as raw_session:
            session = DatabaseSession(raw_session)
            try:
                yield session
            except BaseException:
                await raw_session.rollback()
                raise
            else:
                await raw_session.commit()
        # Publish only after commit succeeds and the connection is released.
        await session._committed()  # type: ignore  # noqa: SLF001

    async def dispose(self) -> None:
        """Dispose the SQLAlchemy pool and make this database terminal.

        Repeated disposal is safe during application shutdown.
        """
        if self._disposed:
            return
        await self._engine.dispose()
        self._disposed = True

    def migration_config(self, *, script_location: str | Path) -> Config:
        """Create an Alembic config with URL and model metadata.

        Args:
            script_location: Existing Alembic script directory.

        Returns:
            Alembic configuration ready for standard command functions.

        Notes:
            The URL contains database credentials. Treat the returned config
            as secret and do not log it.
        """
        config = Config()
        config.set_main_option("script_location", str(script_location))
        connection_url = self._url.render_as_string(hide_password=False)
        config.set_main_option(
            "sqlalchemy.url",
            connection_url.replace("%", "%%"),
        )
        config.attributes["target_metadata"] = Model.metadata
        return config

    @staticmethod
    def _normalize_url(url: str | URL) -> URL:
        """Validate and normalize a supported PostgreSQL driver URL.

        Args:
            url: URL string or SQLAlchemy URL supplied by the application.

        Returns:
            A URL configured for SQLAlchemy's async Psycopg 3 dialect.

        Raises:
            ValueError: If parsing fails or another dialect is requested.
        """
        try:
            parsed = make_url(url)
        except (ArgumentError, TypeError, ValueError) as error:
            message = (
                "Database requires a valid PostgreSQL URL using Psycopg 3."
            )
            raise ValueError(message) from error

        if parsed.drivername in {"postgres", "postgresql"}:
            return parsed.set(drivername="postgresql+psycopg")
        if parsed.drivername == "postgresql+psycopg":
            return parsed

        message = (
            "Database requires a PostgreSQL URL using the Psycopg 3 driver."
        )
        raise ValueError(message)

    @staticmethod
    def _register_vector_types(
        dbapi_connection: AdaptedConnection,
        connection_record: ConnectionPoolEntry,
    ) -> None:
        """Register pgvector codecs on each async Psycopg connection.

        Args:
            dbapi_connection: SQLAlchemy's adapted async connection.
            connection_record: Pool record for the new physical connection.
        """
        _ = connection_record
        dbapi_connection.run_async(Database._register_vector_async)

    @staticmethod
    async def _register_vector_async(
        connection: AsyncConnection[tuple[object, ...]],
    ) -> None:
        """Register pgvector types through its async adapter.

        Args:
            connection: Psycopg async connection from SQLAlchemy's adapter.
        """
        await register_vector_async(connection)


__all__ = ["Database"]
