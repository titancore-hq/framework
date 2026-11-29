"""Expose small model conveniences over SQLAlchemy declarative mapping.

The scoped session owns persistence and tracks all model changes.
"""

from typing import Self

from sqlalchemy.orm import DeclarativeBase

from titanspan.database.query import Query
from titanspan.database.query.builder import Column
from titanspan.database.session import current_session


class Model(DeclarativeBase):
    """Map application models with native SQLAlchemy.

    Model writes flush through the scoped session. The caller commits.
    """

    @classmethod
    def query(cls) -> Query[Self]:
        """Start a query for this model.

        Returns:
            A new fluent query.
        """
        return Query(cls)

    @classmethod
    def where(cls, column: Column, value: object, op: str = "=") -> Query[Self]:
        """Start a query with a bound column comparison.

        Args:
            column: Mapped column name or attribute.
            value: Value to compare against.
            op: Supported comparison operator.

        Returns:
            A filtered query.
        """
        return cls.query().where(column, value, op)

    @classmethod
    def with_(cls, *relationships: str) -> Query[Self]:
        """Start a query with eager relationship loading.

        Args:
            *relationships: Direct mapped relationship names.

        Returns:
            A query with native loader options.
        """
        return cls.query().with_(*relationships)

    @classmethod
    async def all(cls) -> list[Self]:
        """Read all instances of this model.

        Returns:
            The mapped instances.
        """
        return await cls.query().get()

    @classmethod
    async def find(cls, identity: object) -> Self | None:
        """Find an instance by its native primary key identity.

        Args:
            identity: Primary key value, tuple, or dictionary.

        Returns:
            The mapped instance or None.
        """
        return await (await current_session()).get(cls, identity)

    @classmethod
    async def create(cls, **values: object) -> Self:
        """Create and flush an instance in the current transaction.

        Args:
            **values: Native SQLAlchemy constructor values.

        Returns:
            The new model, including SQLAlchemy-generated values.
        """
        instance = cls(**values)
        await instance.save()
        return instance

    async def save(self) -> None:
        """Add and flush this instance in the active session.

        SQLAlchemy tracks which changes to write.
        """
        session = await current_session()
        session.add(self)
        await session.flush()

    async def delete(self) -> None:
        """Mark and flush this instance for deletion.

        The caller controls commit and rollback.
        """
        session = await current_session()
        await session.delete(self)
        await session.flush()
