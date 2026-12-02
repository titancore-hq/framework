"""Compose application factory attributes with native ORM constructors.

The existing database session owns writes and transaction boundaries.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from copy import copy
from typing import Self

from titancore.contracts.database import Database as DatabaseContract
from titancore.database.model import Model


class Factory[ModelT: Model](ABC):
    """Build independent models from application-owned definitions.

    State and count methods return clones and never alter shared definitions.
    """

    model: type[ModelT]

    def __init__(self) -> None:
        """Initialize immutable-by-convention factory state.

        Application subclasses provide only their model and definition.
        """
        self._count: int | None = None
        self._states: tuple[Mapping[str, object], ...] = ()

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
        result = copy(self)
        result._count = count  # noqa: SLF001
        return result

    def state(self, attributes: Mapping[str, object]) -> Self:
        """Append a copied attribute state.

        Args:
            attributes: State applied after the definition.
        """
        result = copy(self)
        result._states = (*self._states, dict(attributes))  # noqa: SLF001
        return result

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
                values.update(state)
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
        async with database.session() as session:
            saved = [
                await session.create(self.model, **values)
                for values in self._attributes(attributes)
            ]
        return saved[0] if self._count is None else saved


__all__ = ["Factory"]
