"""Own async PostgreSQL sessions and unit-of-work transactions.

The SQLAlchemy engine and sessionmaker implement connection pooling, ORM
identity management, and transaction mechanics.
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
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from titanspan.database.model import Model
from titanspan.database.query import Query

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from pathlib import Path

    from psycopg import AsyncConnection
    from sqlalchemy.engine import URL
    from sqlalchemy.engine.interfaces import AdaptedConnection
    from sqlalchemy.pool import ConnectionPoolEntry


class Database:
    """Manage one async SQLAlchemy engine for PostgreSQL and pgvector.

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
        """Open one async session and commit or roll back its unit of work.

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

    async def dispose(self) -> None:
        """Dispose the SQLAlchemy pool and make this database terminal.

        Repeated disposal is safe, including when Dishka finalizes providers.
        """
        if self._disposed:
            return
        await self._engine.dispose()
        self._disposed = True

    def migration_config(self, *, script_location: str | Path) -> Config:
        """Create an Alembic config with this URL and model metadata.

        Args:
            script_location: Existing Alembic script directory.

        Returns:
            Alembic configuration ready for standard ``command`` functions.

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
        """Validate and normalize the supported PostgreSQL driver URL.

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
            dbapi_connection: SQLAlchemy's adapted async driver connection.
            connection_record: Pool record for the new physical connection.
        """
        _ = connection_record
        dbapi_connection.run_async(Database._register_vector_async)

    @staticmethod
    async def _register_vector_async(
        connection: AsyncConnection[tuple[object, ...]],
    ) -> None:
        """Register pgvector types through pgvector-python's async adapter.

        Args:
            connection: Psycopg async connection from SQLAlchemy's adapter.
        """
        # Psycopg supplies its typed async connection to pgvector-python.
        await register_vector_async(connection)


class DatabaseSession:
    """Expose model-oriented operations over one SQLAlchemy async session.

    The owning ``Database`` context controls commit, rollback, and close.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Wrap an application- or request-scoped AsyncSession.

        Args:
            session: SQLAlchemy session whose lifecycle is externally managed.
        """
        self._session = session

    def query[ModelT: Model](self, model: type[ModelT]) -> Query[ModelT]:
        """Start a fluent query for a mapped model.

        Args:
            model: SQLAlchemy declarative model to query.

        Returns:
            A chainable query bound to this session.
        """
        return Query(self._session, model)

    async def create[ModelT: Model](
        self,
        model: type[ModelT],
        **values: object,
    ) -> ModelT:
        """Create and flush one mapped model instance.

        Args:
            model: SQLAlchemy declarative model to create.
            **values: Mapped attributes assigned to the new instance.

        Returns:
            The persisted-in-transaction model instance.
        """
        instance = model(**values)
        self._session.add(instance)
        await self._session.flush()
        return instance

    async def save[ModelT: Model](self, instance: ModelT) -> ModelT:
        """Add or update one model instance in the current unit of work.

        Args:
            instance: Mapped model to add or update.

        Returns:
            The flushed model instance.
        """
        managed = await self._session.merge(instance)
        await self._session.flush()
        return managed

    async def find[ModelT: Model](
        self,
        model: type[ModelT],
        identity: object,
    ) -> ModelT | None:
        """Look up one mapped model by its primary key.

        Args:
            model: SQLAlchemy declarative model to load.
            identity: Primary key value.

        Returns:
            The matching model instance or ``None``.
        """
        return await self._session.get(model, identity)

    async def delete(self, instance: Model) -> None:
        """Mark one mapped model for deletion in the current unit of work.

        Args:
            instance: Model instance to delete.
        """
        await self._session.delete(instance)
        await self._session.flush()

    async def flush(self) -> None:
        """Flush pending model changes to PostgreSQL without committing.

        The surrounding database session still owns the transaction boundary.
        """
        await self._session.flush()


__all__ = ["Database", "DatabaseSession"]
