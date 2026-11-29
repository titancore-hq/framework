"""Expose the native database session and transaction scope.

The database component provides the application-owned session factory.
"""

from contextlib import AbstractAsyncContextManager

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncSessionTransaction,
    async_sessionmaker,
)

from titanspan.database.session import current_session, session_scope


class DB:
    """Access SQLAlchemy services bound to the current task.

    Request injection and explicit scopes use the same binding.
    """

    @staticmethod
    def scope(
        factory: async_sessionmaker[AsyncSession],
    ) -> AbstractAsyncContextManager[AsyncSession]:
        """Create a fresh scope for a workflow or background task.

        Args:
            factory: Application-owned SQLAlchemy session factory.

        Returns:
            An asynchronous scope that closes the session on exit.
        """
        return session_scope(factory)

    @staticmethod
    async def session() -> AsyncSession:
        """Get the scoped native SQLAlchemy session.

        Returns:
            The session used by model and query operations.
        """
        return current_session()

    @staticmethod
    def transaction() -> AsyncSessionTransaction:
        """Open a native transaction or a savepoint inside one.

        Returns:
            A context that commits on success and rolls back on error.
        """
        session = current_session()
        if session.in_transaction():
            return session.begin_nested()
        return session.begin()
