"""Build native SQLAlchemy statements from mapped names and attributes.

The builder owns a single fluent chain. SQLAlchemy binds values and emits SQL.
"""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Self, cast

from sqlalchemy import delete, func, inspect, select, tuple_, update
from sqlalchemy.orm import DeclarativeBase, InstrumentedAttribute, selectinload
from sqlalchemy.sql import ColumnElement, Select
from sqlalchemy.sql.operators import ColumnOperators

from titanspan.database.session import current_session
from titanspan.database.vector.store import l2_distance

if TYPE_CHECKING:
    from sqlalchemy.engine import CursorResult

type _MutationResult = CursorResult[Any]

_OPERATORS = {
    "=": ColumnOperators.__eq__,
    "!=": ColumnOperators.__ne__,
    "<": ColumnOperators.__lt__,
    "<=": ColumnOperators.__le__,
    ">": ColumnOperators.__gt__,
    ">=": ColumnOperators.__ge__,
}

type Column = str | InstrumentedAttribute[Any]


class Query[ModelT: DeclarativeBase]:
    """Compose and run one fluent query for a mapped model.

    Use the native statement for advanced SQLAlchemy operations.
    """

    def __init__(self, model: type[ModelT]) -> None:
        """Select the model and inspect its mapped attributes.

        Args:
            model: Native SQLAlchemy declarative model.
        """
        self.model = model
        self.statement: Select[ModelT] = select(model)
        self._limit: int | None = None

    def _column(self, column: Column) -> InstrumentedAttribute[Any]:
        """Resolve a column that belongs to this model.

        Args:
            column: Mapped column name or mapped attribute.

        Returns:
            The model's native column attribute.

        Raises:
            ValueError: If the input is not a column of this model.
        """
        name = column if isinstance(column, str) else column.key
        if name in inspect(self.model).column_attrs:
            attribute: InstrumentedAttribute[Any] = getattr(self.model, name)
            if isinstance(column, str) or attribute is column:
                return attribute
        message = f"Unknown mapped column: {name}"
        raise ValueError(message)

    def where(self, column: Column, value: object, op: str = "=") -> Self:
        """Add a bound column comparison.

        Args:
            column: Mapped column name or attribute.
            value: Value to compare against.
            op: One of the supported comparison operators.

        Returns:
            The query with the new predicate.

        Raises:
            ValueError: If the operator or mapped column is unsupported.
        """
        predicate = _OPERATORS.get(op)
        if predicate is None:
            message = f"Unsupported comparison operator: {op}"
            raise ValueError(message)
        expression = cast(
            "ColumnElement[bool]",
            predicate(
                self._column(column),
                value,
            ),
        )
        self.statement = self.statement.where(expression)
        return self

    def where_in(self, column: Column, values: Sequence[object]) -> Self:
        """Filter rows using a list of bound values.

        Args:
            column: Mapped column name or attribute.
            values: Values to include.

        Returns:
            The filtered query.
        """
        self.statement = self.statement.where(self._column(column).in_(values))
        return self

    def where_null(self, column: Column) -> Self:
        """Filter rows whose mapped column is null.

        Args:
            column: Mapped column name or attribute.

        Returns:
            The filtered query.
        """
        self.statement = self.statement.where(self._column(column).is_(None))
        return self

    def order_by(self, column: Column, *, descending: bool = False) -> Self:
        """Add ordering for a mapped column.

        Args:
            column: Mapped column name or attribute.
            descending: Sort from the highest value to the lowest value.

        Returns:
            The ordered query.
        """
        attribute = self._column(column)
        order = attribute.desc() if descending else attribute.asc()
        self.statement = self.statement.order_by(order)
        return self

    def limit(self, size: int) -> Self:
        """Limit results to a number of rows.

        Args:
            size: Maximum row count.

        Returns:
            The limited query.
        """
        self._limit = size
        self.statement = self.statement.limit(size)
        return self

    def offset(self, size: int) -> Self:
        """Skip the specified number of rows.

        Args:
            size: Number of rows to skip.

        Returns:
            The query with an offset.
        """
        self.statement = self.statement.offset(size)
        return self

    def with_(self, *relationships: str) -> Self:
        """Load mapped relationships with SQLAlchemy select-in loading.

        Args:
            *relationships: Direct relationship names on the model.

        Returns:
            The query with native loader options.

        Raises:
            ValueError: If a name is not a mapped relationship.
        """
        mapped = inspect(self.model).relationships
        for name in relationships:
            if name not in mapped:
                message = f"Unknown mapped relationship: {name}"
                raise ValueError(message)
            self.statement = self.statement.options(
                selectinload(getattr(self.model, name)),
            )
        return self

    def nearest(self, column: Column, vector: Sequence[float]) -> Self:
        """Replace ordering with ascending Euclidean vector distance.

        Args:
            column: Mapped pgvector column.
            vector: Query vector supplied by the application.

        Returns:
            The query ordered by Euclidean distance.
        """
        distance = l2_distance(self._column(column), vector)
        self.statement = self.statement.order_by(None).order_by(distance)
        return self

    async def get(self) -> list[ModelT]:
        """Fetch the mapped results of this statement.

        Returns:
            The selected model instances.
        """
        return list(
            (await (await current_session()).scalars(self.statement)).unique()
        )

    async def first(self) -> ModelT | None:
        """Return the first result of the configured selection.

        Returns:
            A model instance or None.
        """
        statement = self.statement.limit(0 if self._limit == 0 else 1)
        return (await (await current_session()).scalars(statement)).first()

    async def find(self, identity: object) -> ModelT | None:
        """Find a primary key within the current selection.

        Args:
            identity: Primary key value or tuple for a composite key.

        Returns:
            The matching model or None.

        Raises:
            ValueError: If the number of key values is incorrect.
        """
        keys = inspect(self.model).primary_key
        values = (
            cast("tuple[object, ...]", identity)
            if isinstance(identity, tuple)
            else (identity,)
        )
        if len(values) != len(keys):
            message = "The primary key has an incorrect number of values."
            raise ValueError(message)
        statement = self.statement.where(
            *(key == value for key, value in zip(keys, values, strict=True)),
        )
        return (await (await current_session()).scalars(statement)).first()

    async def count(self) -> int:
        """Count rows in the current selection, including limits.

        Returns:
            The number of rows selected.
        """
        statement = select(func.count()).select_from(self.statement.subquery())
        return (await (await current_session()).execute(statement)).scalar_one()

    async def exists(self) -> bool:
        """Check whether the current selection contains a row.

        Returns:
            True if a row exists.
        """
        return (
            await (await current_session()).execute(
                select(self.statement.exists()),
            )
        ).scalar_one()

    def _selected_keys(self) -> ColumnElement[bool]:
        """Build a predicate from the primary keys in the current selection.

        Returns:
            A bound key predicate for native bulk operations.
        """
        keys = inspect(self.model).primary_key
        selected = self.statement.with_only_columns(
            *keys,
            maintain_column_froms=True,
        ).correlate(None)
        return tuple_(*keys).in_(selected)

    async def update(self, **values: object) -> int:
        """Update selected rows in the current transaction.

        Args:
            **values: Mapped column names and values to update.

        Returns:
            The number of affected rows.
        """
        attributes = {
            self._column(name): value for name, value in values.items()
        }
        result = await (await current_session()).execute(
            update(self.model).where(self._selected_keys()).values(attributes),
        )
        return cast("_MutationResult", result).rowcount

    async def delete(self) -> int:
        """Delete selected rows in the current transaction.

        Returns:
            The number of affected rows.
        """
        result = await (await current_session()).execute(
            delete(self.model).where(self._selected_keys()),
        )
        return cast("_MutationResult", result).rowcount
