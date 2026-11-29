"""Bind a native SQLAlchemy session to its owning asynchronous task.

Model methods use the same session as explicit database operations.
"""

from asyncio import current_task
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import cast

from dishka.exceptions import NoFactoryError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncSessionTransaction,
    async_sessionmaker,
)
from sqlalchemy.orm import SessionTransactionOrigin

from titanspan.container.injection import ActiveScope, current_scope

type _Binding = tuple[AsyncSession, object, ActiveScope | None]

_binding: ContextVar[_Binding | None] = ContextVar(
    "titanspan_database_session",
    default=None,
)


def _execution_scope() -> ActiveScope | None:
    """Read the facade scope when running in a framework execution.

    Explicit database scopes can also operate with a standalone factory.
    """
    try:
        return current_scope()
    except RuntimeError:
        return None


async def current_session() -> AsyncSession:
    """Return the current native session or resolve it from the scope.

    Explicit sessions remain restricted to their original task.
    """
    scope = _execution_scope()
    binding = _binding.get()
    message = "Open a database session scope in this task first."
    if binding is not None and binding[2] is scope:
        if binding[1] is not current_task():
            raise RuntimeError(message)
        return binding[0]
    if scope is None:
        raise RuntimeError(message)
    try:
        return await scope.make(AsyncSession)
    except NoFactoryError as exc:
        raise RuntimeError(message) from exc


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
        token = _binding.set((session, current_task(), _execution_scope()))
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
    session = await current_session()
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
