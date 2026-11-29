"""Bind a native SQLAlchemy session to its owning asynchronous task.

Model methods use the same session as explicit database operations.
"""

from asyncio import current_task
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import cast

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncSessionTransaction,
    async_sessionmaker,
)
from sqlalchemy.orm import SessionTransactionOrigin

_binding: ContextVar[tuple[AsyncSession, object] | None] = ContextVar(
    "titanspan_database_session",
    default=None,
)


def current_session() -> AsyncSession:
    """Return the SQLAlchemy session owned by this task.

    Returns:
        The current scoped session.

    Raises:
        RuntimeError: If this task does not own an active session.
    """
    binding = _binding.get()
    if binding is None or binding[1] is not current_task():
        message = "Open a database session scope in this task first."
        raise RuntimeError(message)
    return binding[0]


@asynccontextmanager
async def session_scope(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    """Open and close a session in the current task.

    Args:
        factory: Application-owned native session factory.

    Yields:
        The native session. The caller controls the transaction.
    """
    async with factory() as session:
        # Context variables propagate to children. Check the task on access
        # so a child cannot reuse its parent's SQLAlchemy session.
        token = _binding.set((session, current_task()))
        try:
            yield session
        finally:
            _binding.reset(token)


@asynccontextmanager
async def transaction_scope() -> AsyncGenerator[AsyncSessionTransaction]:
    """Manage the native transaction for an explicit application block.

    Take ownership of an implicit transaction. Use a native savepoint
    inside a transaction that already has an explicit owner.

    Yields:
        The native transaction managed by the block.
    """
    session = current_session()
    existing = session.sync_session.get_transaction()
    if existing is None:
        async with session.begin() as transaction:
            yield transaction
        return

    key = "titanspan.adopted_transaction"
    if (
        existing.origin is not SessionTransactionOrigin.AUTOBEGIN
        or session.in_nested_transaction()
        or session.info.get(key) is existing
    ):
        async with session.begin_nested() as transaction:
            yield transaction
        return

    # SQLAlchemy has already entered the implicit transaction. Re-entering
    # its context manager would try to start another root transaction.
    transaction = cast("AsyncSessionTransaction", session.get_transaction())
    session.info[key] = existing
    try:
        yield transaction
        await transaction.commit()
    except BaseException:
        await session.rollback()
        raise
    finally:
        session.info.pop(key, None)
