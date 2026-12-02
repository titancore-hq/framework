"""Define the public database unit-of-work contract.

The contract keeps database facades independent from ORM implementation code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from titancore.database.model import Model
    from titancore.database.query import Query


@runtime_checkable
class DatabaseSession(Protocol):
    """Represent one framework-owned database unit of work.

    The caller can query and mutate mapped models within this unit of work.
    """

    def after_commit(self, callback: Callable[[], Awaitable[object]]) -> None:
        """Schedule an async callback after successful transaction commit.

        Args:
            callback: Async publication attempted after connection release.
        """
        ...

    def query[ModelT: Model](self, model: type[ModelT]) -> Query[ModelT]:
        """Start a fluent query for a mapped model.

        Args:
            model: SQLAlchemy declarative model to query.

        Returns:
            A chainable query bound to this session.
        """
        ...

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
        ...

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
        ...

    async def insert[ModelT: Model](self, instance: ModelT) -> ModelT:
        """Insert a constructed model without replacing existing identities.

        Args:
            instance: New native application model.
        """
        ...

    async def save[ModelT: Model](self, instance: ModelT) -> ModelT:
        """Add or update one model instance in the current unit of work.

        Args:
            instance: Mapped model to add or update.

        Returns:
            The flushed model instance managed by this session.
        """
        ...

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
        ...

    async def delete(self, instance: Model) -> None:
        """Mark one mapped model for deletion in the current unit of work.

        Args:
            instance: Model instance to delete.
        """
        ...

    async def flush(self) -> None:
        """Flush pending changes without committing the transaction.

        The owning database context retains commit responsibility.
        """
        ...


__all__ = ["DatabaseSession"]
