"""Define the SQLAlchemy declarative base used by Titancore models.

SQLAlchemy owns object mapping and schema metadata.
"""

from __future__ import annotations

from importlib import import_module
from re import sub as _re_sub
from typing import TYPE_CHECKING, Self, cast

from sqlalchemy import inspect as _sqlalchemy_inspect
from sqlalchemy.orm import DeclarativeBase

from titancore.contracts.database.factory import Factory as FactoryContract

if TYPE_CHECKING:
    from collections.abc import Mapping


def _snake_case(name: str) -> str:
    """Convert a class name to its snake-case factory module stem.

    Args:
        name: Model class name to convert.

    Returns:
        Snake-case module stem for the conventional factory file.
    """
    first = _re_sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return _re_sub(r"([a-z0-9])([A-Z])", r"\1_\2", first).lower()


class Model(DeclarativeBase):
    """Base class for application-owned PostgreSQL models.

    Applications declare mapped columns and relationships with SQLAlchemy's
    public ORM mapping API.
    """

    def fill(self, attributes: Mapping[str, object]) -> Self:
        """Assign mapped attributes from a mapping without persisting.

        Args:
            attributes: Attribute names and values to assign.

        Returns:
            This model instance for fluent composition.

        Raises:
            AttributeError: If a key is not a mapped attribute.
        """
        mapped = _sqlalchemy_inspect(type(self)).attrs
        for key, item in attributes.items():
            if key not in mapped:
                message = f"Model has no mapped attribute '{key}'."
                raise AttributeError(message)
            setattr(self, key, item)
        return self

    @classmethod
    def factory(cls, count: int | None = None) -> FactoryContract[Self]:
        """Resolve the application's conventional factory declaration.

        Args:
            count: Optional number of independent model instances.

        Returns:
            Factory from database.factories.<model_name>_factory.
        """
        module = import_module(
            f"database.factories.{_snake_case(cls.__name__)}_factory"
        )
        selected: object = getattr(module, cls.__name__ + "Factory")
        if not isinstance(selected, type):
            message = "Model factories must extend the framework Factory."
            raise TypeError(message)
        factory: object = selected()
        if not isinstance(factory, FactoryContract):
            message = "Model factories must implement the Factory contract."
            raise TypeError(message)
        factory = cast("FactoryContract[Self]", factory)
        if factory.model is not cls:
            message = "The conventional factory must target this model."
            raise TypeError(message)
        return factory if count is None else factory.count(count)


__all__ = ["Model"]
