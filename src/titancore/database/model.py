"""Define the SQLAlchemy declarative base used by Titancore models.

SQLAlchemy owns object mapping and schema metadata.
"""

from __future__ import annotations

from importlib import import_module
from typing import Self, cast

from sqlalchemy.orm import DeclarativeBase

from titancore.contracts.database.factory import Factory as FactoryContract
from titancore.support.str import Str


class Model(DeclarativeBase):
    """Base class for application-owned PostgreSQL models.

    Applications declare mapped columns and relationships with SQLAlchemy's
    public ORM mapping API.
    """

    @classmethod
    def factory(cls, count: int | None = None) -> FactoryContract[Self]:
        """Resolve the application's conventional factory declaration.

        Args:
            count: Optional number of independent model instances.

        Returns:
            Factory from database.factories.<model_name>_factory.
        """
        module = import_module(
            f"database.factories.{Str.snake(cls.__name__)}_factory"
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
