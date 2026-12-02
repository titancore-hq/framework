"""Describe model factory composition without depending on its implementation.

The model convention depends on this structural boundary only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from faker import Faker

    from titancore.contracts.database.database import Database
    from titancore.database.model import Model


@runtime_checkable
class Factory[ModelT: Model](Protocol):
    """Compose application models with optional persistence.

    SQLAlchemy owns actual model and relationship operations.
    """

    model: type[ModelT]
    faker: Faker

    def count(self, count: int) -> Self:
        """Select an explicit model count.

        Args:
            count: Nonnegative number of models.
        """
        ...

    def state(
        self,
        attributes: Mapping[str, object]
        | Callable[[dict[str, object]], Mapping[str, object]],
    ) -> Self:
        """Append static or computed model attributes.

        Args:
            attributes: Application-owned state declaration.
        """
        ...

    def make(
        self, attributes: Mapping[str, object] | None = None
    ) -> ModelT | list[ModelT]:
        """Construct models without writing them.

        Args:
            attributes: Final attribute overrides.
        """
        ...

    async def create(
        self, database: Database, attributes: Mapping[str, object] | None = None
    ) -> ModelT | list[ModelT]:
        """Persist models through the application's unit of work.

        Args:
            database: Application-owned database resource.
            attributes: Final attribute overrides.
        """
        ...

    def after_making(self, callback: Callable[[ModelT], None]) -> Self:
        """Register a synchronous construction callback.

        Args:
            callback: Model customization callback.
        """
        ...

    def after_creating(self, callback: Callable[[ModelT], object]) -> Self:
        """Register a post-commit callback.

        Args:
            callback: Application completion callback.
        """
        ...

    def for_(self, parent: Model, relationship: str) -> Self:
        """Associate a native parent model.

        Args:
            parent: Existing related model.
            relationship: Native relationship attribute.
        """
        ...

    def has[RelatedT: Model](
        self, factory: Factory[RelatedT], relationship: str
    ) -> Self:
        """Construct related models with native ORM cascades.

        Args:
            factory: Related factory declaration.
            relationship: Native relationship attribute.
        """
        ...


__all__ = ["Factory"]
