"""Compose application factory attributes with native ORM constructors.

The existing database session owns writes and transaction boundaries.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from copy import copy
from typing import TYPE_CHECKING, Self

from faker import Faker

from titancore.contracts.database.factory import Factory as FactoryContract
from titancore.database.model import Model
from titancore.support.callbacks import resolve_awaitable

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from titancore.contracts.database import Database as DatabaseContract


class Factory[ModelT: Model](FactoryContract[ModelT], ABC):
    """Build independent models from application-owned definitions.

    State and count methods return clones and never alter shared definitions.
    """

    model: type[ModelT]

    def __init__(self) -> None:
        """Initialize immutable-by-convention factory state.

        Application subclasses provide only their model and definition.
        """
        self.faker = Faker()
        self._after_making: tuple[Callable[[ModelT], None], ...] = ()
        self._after_creating: tuple[Callable[[ModelT], object], ...] = ()
        self._count: int | None = None
        self._states: tuple[
            Mapping[str, object]
            | Callable[[dict[str, object]], Mapping[str, object]],
            ...,
        ] = ()

    @abstractmethod
    def definition(self) -> dict[str, object]:
        """Return fresh attributes for one native model.

        Returns:
            Application-owned model defaults.
        """
        ...

    def count(self, count: int) -> Self:
        """Select the number of independent models to construct.

        Args:
            count: Nonnegative model count.
        """
        if count < 0:
            message = "Factory counts must be nonnegative."
            raise ValueError(message)
        return self._clone(_count=count)

    def state(
        self,
        attributes: Mapping[str, object]
        | Callable[[dict[str, object]], Mapping[str, object]],
    ) -> Self:
        """Append a copied attribute state.

        Args:
            attributes: State applied after the definition.
        """
        states = (
            *self._states,
            attributes if callable(attributes) else dict(attributes),
        )
        return self._clone(_states=states)

    def after_making(self, callback: Callable[[ModelT], None]) -> Self:
        """Append a synchronous callback after native model construction.

        Args:
            callback: Application model customization callback.
        """
        return self._clone(_after_making=(*self._after_making, callback))

    def after_creating(self, callback: Callable[[ModelT], object]) -> Self:
        """Append a sync or async callback after persistence commits.

        Args:
            callback: Application callback over the committed model.
        """
        callbacks = (*self._after_creating, callback)
        return self._clone(_after_creating=callbacks)

    def _clone(self, **changes: object) -> Self:
        """Copy this factory with the given state fields replaced.

        Args:
            changes: Private state fields to replace on the copy.

        Returns:
            The modified copy; this factory remains unchanged.
        """
        result = copy(self)
        vars(result).update(changes)
        return result

    def for_(self, parent: Model, relationship: str) -> Self:
        """Assign an existing parent through a native ORM relationship.

        Args:
            parent: Related application model.
            relationship: Mapped relationship attribute.
        """
        return self.state({relationship: parent})

    def has[RelatedT: Model](
        self, factory: FactoryContract[RelatedT], relationship: str
    ) -> Self:
        """Build fresh related objects using native ORM cascade persistence.

        Args:
            factory: Related model factory and count declaration.
            relationship: Mapped relationship attribute.
        """
        return self.state(lambda _values: {relationship: factory.make()})

    def make(
        self, attributes: Mapping[str, object] | None = None
    ) -> ModelT | list[ModelT]:
        """Build native model objects without persistence.

        Args:
            attributes: Final attribute overrides.

        Returns:
            One model or the explicitly requested collection.
        """
        models = [
            self.model(**values) for values in self._attributes(attributes)
        ]
        for model in models:
            for callback in self._after_making:
                callback(model)
        return models[0] if self._count is None else models

    def _attributes(
        self, attributes: Mapping[str, object] | None
    ) -> list[dict[str, object]]:
        """Compose fresh model attributes for construction or insertion.

        Args:
            attributes: Final attribute overrides.

        Returns:
            Independent attribute mappings in requested model order.
        """
        results: list[dict[str, object]] = []
        for _index in range(1 if self._count is None else self._count):
            values = dict(self.definition())
            for state in self._states:
                values.update(state(dict(values)) if callable(state) else state)
            values.update(attributes or {})
            results.append(values)
        return results

    async def create(
        self,
        database: DatabaseContract,
        attributes: Mapping[str, object] | None = None,
    ) -> ModelT | list[ModelT]:
        """Persist generated models through one native unit of work.

        Args:
            database: Framework database resource.
            attributes: Final attribute overrides.

        Returns:
            Committed native model objects.
        """
        constructed = self.make(attributes)
        models = constructed if isinstance(constructed, list) else [constructed]
        async with database.session() as session:
            saved = [await session.insert(model) for model in models]
        for model in saved:
            for callback in self._after_creating:
                await resolve_awaitable(callback(model))
        return saved[0] if self._count is None else saved


__all__ = ["Factory"]
