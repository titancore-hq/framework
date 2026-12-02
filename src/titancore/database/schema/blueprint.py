"""Collect typed native schema elements for one Alembic operation.

No SQL grammar or migration engine is implemented here.
"""

from collections.abc import Mapping, Sequence
from typing import cast

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.type_api import TypeEngine

from titancore.database import VECTOR
from titancore.database.schema.column_definition import ColumnDefinition


class Blueprint:
    """Describe one application's table with fluent native elements.

    Column and index execution belongs to the schema builder.
    """

    def __init__(self, name: str) -> None:
        """Start an empty table declaration.

        Args:
            name: Trusted application table identifier.
        """
        self.name = name
        self.columns: list[ColumnDefinition] = []
        self.unique_constraints: list[tuple[str, ...]] = []
        self.check_constraints: list[str] = []
        self.indexes: list[
            tuple[str | None, Sequence[str], str | None, Mapping[str, str]]
        ] = []
        self.dropped_columns: list[str] = []

    def _column[ValueT](
        self, name: str, kind: TypeEngine[ValueT]
    ) -> ColumnDefinition:
        """Append one native typed column.

        Args:
            name: Column identifier.
            kind: SQLAlchemy type.

        Returns:
            A fluent column definition.
        """
        result = ColumnDefinition(
            cast("Column[object]", Column(name, kind, nullable=False))
        )
        self.columns.append(result)
        return result

    def id(self, name: str = "id") -> ColumnDefinition:
        """Declare an auto-generated primary key.

        Args:
            name: Primary-key column name.
        """
        return self._column(name, BigInteger()).primary()

    def string(self, name: str, length: int = 255) -> ColumnDefinition:
        """Declare bounded text.

        Args:
            name: Column identifier.
            length: Maximum character length.
        """
        return self._column(name, String(length))

    def text(self, name: str) -> ColumnDefinition:
        """Declare unbounded text.

        Args:
            name: Column identifier.
        """
        return self._column(name, Text())

    def integer(self, name: str) -> ColumnDefinition:
        """Declare an integer.

        Args:
            name: Column identifier.
        """
        return self._column(name, Integer())

    def boolean(self, name: str) -> ColumnDefinition:
        """Declare a boolean.

        Args:
            name: Column identifier.
        """
        return self._column(name, Boolean())

    def uuid(self, name: str) -> ColumnDefinition:
        """Declare a PostgreSQL UUID.

        Args:
            name: Column identifier.
        """
        return self._column(name, Uuid())

    def date(self, name: str) -> ColumnDefinition:
        """Declare a date.

        Args:
            name: Column identifier.
        """
        return self._column(name, Date())

    def timestamp(self, name: str) -> ColumnDefinition:
        """Declare a timezone-aware timestamp.

        Args:
            name: Column identifier.
        """
        return self._column(name, DateTime(timezone=True))

    def timestamps(self) -> None:
        """Declare nullable creation and update timestamps.

        Applications own timestamp values during writes.
        """
        self.timestamp("created_at").nullable()
        self.timestamp("updated_at").nullable()

    def jsonb(self, name: str) -> ColumnDefinition:
        """Declare PostgreSQL binary JSON.

        Args:
            name: Column identifier.
        """
        return self._column(name, JSONB())

    def vector(self, name: str, dimensions: int) -> ColumnDefinition:
        """Declare a pgvector column.

        Args:
            name: Column identifier.
            dimensions: Application embedding dimension.
        """
        return self._column(name, VECTOR(dimensions))

    def foreign_id(self, name: str) -> ColumnDefinition:
        """Declare a conventional integer reference column.

        Args:
            name: Column identifier.
        """
        return self._column(name, BigInteger())

    def unique(self, columns: Sequence[str]) -> None:
        """Declare composite uniqueness.

        Args:
            columns: Ordered column identifiers.
        """
        self.unique_constraints.append(tuple(columns))

    def check(self, expression: str) -> None:
        """Declare a trusted native check expression.

        Args:
            expression: Application migration SQL expression.
        """
        self.check_constraints.append(expression)

    def index(
        self,
        columns: Sequence[str],
        *,
        name: str | None = None,
        using: str | None = None,
        operators: Mapping[str, str] | None = None,
    ) -> None:
        """Declare an index using native PostgreSQL options.

        Args:
            columns: Indexed column names.
            name: Optional explicit index name.
            using: PostgreSQL index method.
            operators: PostgreSQL column operator classes.
        """
        self.indexes.append((name, columns, using, operators or {}))

    def drop_column(self, name: str) -> None:
        """Request column removal during a table alteration.

        Args:
            name: Existing column identifier.
        """
        self.dropped_columns.append(name)


__all__ = ["Blueprint"]
