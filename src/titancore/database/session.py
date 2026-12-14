"""Expose model operations over one SQLAlchemy async session.

The owning ``Database`` context controls transaction commit, rollback, and
close while this module provides the framework's model-oriented entry points.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from titancore.database.model import Model
from titancore.database.query import Query

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from sqlalchemy.ext.asyncio import AsyncSession

from titancore.contracts.database import (
    DatabaseSession as DatabaseSessionContract,
)


class DatabaseSession(DatabaseSessionContract):
    """Expose model-oriented operations over one async session.

    SQLAlchemy retains ownership of identity tracking and unit-of-work
    mechanics; this class only supplies a small fluent application boundary.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Wrap an application- or request-scoped async session.

        Args:
            session: SQLAlchemy session whose lifecycle is managed externally.
        """
        self._session = session
        self._commit_callbacks: list[Callable[[], Awaitable[object]]] = []

    def after_commit(self, callback: Callable[[], Awaitable[object]]) -> None:
        """Defer publication until this unit of work has committed.

        Args:
            callback: Async operation executed only after successful commit.

        Notes:
            Callback failure cannot undo committed data. Durable atomic
            publication requires an application outbox transaction.
        """
        self._commit_callbacks.append(callback)

    async def committed(self) -> None:
        """Run callbacks after the native transaction and connection close.

        The owning database context calls this once the surrounding
        transaction has committed successfully. Callbacks are discarded
        after their single delivery attempt.
        """
        callbacks, self._commit_callbacks = self._commit_callbacks, []
        for callback in callbacks:
            await callback()

    def query[ModelT: Model](self, model: type[ModelT]) -> Query[ModelT]:
        """Start a fluent query for a mapped model.

        Args:
            model: SQLAlchemy declarative model to query.

        Returns:
            A chainable query bound to this session.
        """
        return Query(self._session, model)

    def where[ModelT: Model](
        self,
        model: type[ModelT],
        column: str,
        *arguments: object,
    ) -> Query[ModelT]:
        """Start a model query with one mapped-column condition.

        Args:
            model: SQLAlchemy declarative model to query.
            column: Mapped model column name.
            *arguments: Value, or operator followed by value.

        Returns:
            A query with the first condition applied.
        """
        return self.query(model).where(column, *arguments)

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
        return await self.insert(model(**values))

    async def insert[ModelT: Model](self, instance: ModelT) -> ModelT:
        """Insert an already constructed model without merge semantics.

        Args:
            instance: New native model, including configured relationships.

        Returns:
            Flushed-in-transaction model instance.
        """
        self._session.add(instance)
        await self._session.flush()
        return instance

    async def save[ModelT: Model](self, instance: ModelT) -> ModelT:
        """Add or update one model instance in the current unit of work.

        Args:
            instance: Mapped model to add or update.

        Returns:
            The flushed model instance managed by this session.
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
        """Flush pending model changes without committing the transaction.

        The surrounding database context still owns the commit boundary.
        """
        await self._session.flush()


__all__ = ["DatabaseSession"]
