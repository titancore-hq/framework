"""Provide a bounded fluent facade over SQLAlchemy ORM statements.

SQLAlchemy compiles each expression and executes the resulting PostgreSQL
statement through the active async session.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import TYPE_CHECKING, Any, cast

# pgvector-python exposes runtime SQLAlchemy types without Pyright stubs.
from pgvector.sqlalchemy import (  # pyright: ignore[reportMissingTypeStubs]
    VECTOR,
)
from sqlalchemy import and_, delete, func, inspect, literal, or_, select, update
from sqlalchemy.orm import Load

from titanspan.database.model import Model

if TYPE_CHECKING:
    from sqlalchemy.engine import CursorResult
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy.orm import InstrumentedAttribute
    from sqlalchemy.sql.elements import ColumnElement
    from sqlalchemy.sql.selectable import Select

_OPERATOR_BUILDERS: dict[
    str,
    Callable[[InstrumentedAttribute[Any], object], ColumnElement[bool]],
] = {
    "=": lambda column, value: column == value,
    "!=": lambda column, value: column != value,
    "<": lambda column, value: column < value,
    "<=": lambda column, value: column <= value,
    ">": lambda column, value: column > value,
    ">=": lambda column, value: column >= value,
    "like": lambda column, value: column.like(value),
    "ilike": lambda column, value: column.ilike(value),
    "is": lambda column, value: column.is_(value),
    "is_not": lambda column, value: column.is_not(value),
}


def _order_direction(value: object) -> str:
    """Validate one application-provided ordering direction.

    Args:
        value: Direction passed through the fluent query API.

    Returns:
        Normalized ``"asc"`` or ``"desc"`` direction.

    Raises:
        TypeError: If the direction is not a string.
        ValueError: If the string is not supported.
    """
    if not isinstance(value, str):
        message = "Order direction must be a string."
        raise TypeError(message)
    normalized = value.casefold()
    if normalized not in {"asc", "desc"}:
        message = "Order direction must be 'asc' or 'desc'."
        raise ValueError(message)
    return normalized


def _non_negative_count(value: object, *, name: str) -> int:
    """Validate a pagination limit or offset before SQL execution.

    Args:
        value: Count passed through the fluent query API.
        name: Human-readable count setting for error messages.

    Returns:
        The validated integer count.

    Raises:
        TypeError: If the value is not an integer or is a boolean.
        ValueError: If the integer is negative.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        message = f"Query {name} must be a non-negative integer."
        raise TypeError(message)
    if value < 0:
        message = f"Query {name} must be a non-negative integer."
        raise ValueError(message)
    return value


class Query[ModelT: Model]:
    """Build Eloquent-style queries from mapped model fields.

    Builder methods return this query for chaining. Terminal methods execute
    through the request's SQLAlchemy ``AsyncSession``.
    """

    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        """Create a query rooted at one mapped model.

        Args:
            session: SQLAlchemy session owned by the database unit of work.
            model: SQLAlchemy declarative model to select or mutate.
        """
        self._session = session
        self._model = model
        self._conditions: list[ColumnElement[bool]] = []
        self._loaders: list[Load] = []
        self._orderings: list[ColumnElement[Any]] = []
        self._limit: int | None = None
        self._offset: int | None = None

    def where(self, column: str, *arguments: object) -> Query[ModelT]:
        """Add an AND condition using a mapped field and bound value.

        Args:
            column: Mapped model column name.
            *arguments: Value, or operator followed by value.

        Returns:
            This query with the condition appended.
        """
        self._conditions.append(self._condition(column, arguments))
        return self

    def or_where(self, column: str, *arguments: object) -> Query[ModelT]:
        """OR a condition with the filters accumulated so far.

        Args:
            column: Mapped model column name.
            *arguments: Value, or operator followed by value.

        Returns:
            This query with the grouped OR condition appended.
        """
        condition = self._condition(column, arguments)
        if self._conditions:
            condition = or_(and_(*self._conditions), condition)
        self._conditions = [condition]
        return self

    def where_null(self, column: str) -> Query[ModelT]:
        """Require a mapped field to contain SQL NULL.

        Args:
            column: Mapped model column name.

        Returns:
            This query with the null condition appended.
        """
        return self.where(column, "is", None)

    def where_not_null(self, column: str) -> Query[ModelT]:
        """Require a mapped field not to contain SQL NULL.

        Args:
            column: Mapped model column name.

        Returns:
            This query with the non-null condition appended.
        """
        return self.where(column, "is_not", None)

    def with_relations(self, *relations: str) -> Query[ModelT]:
        """Eager-load mapped relationships using SQLAlchemy select-in loading.

        Relationship paths can include nested names, such as
        ``"posts.author"``.

        Args:
            *relations: Dot-separated relationship paths.

        Returns:
            This query with the loading options appended.

        Raises:
            ValueError: If a path is empty or does not name relationships.
        """
        for relation in relations:
            self._loaders.append(self._relationship_loader(relation))
        return self

    def order_by(
        self,
        column: str,
        direction: str = "asc",
    ) -> Query[ModelT]:
        """Order results by one mapped field.

        Args:
            column: Mapped model column name.
            direction: ``"asc"`` or ``"desc"``.

        Returns:
            This query with the ordering appended.

        Raises:
            TypeError: If the direction is not a string.
            ValueError: If the field or direction is not supported.
        """
        attribute = self._column(column)
        normalized = _order_direction(direction)
        if normalized == "asc":
            self._orderings.append(attribute.asc())
        else:
            self._orderings.append(attribute.desc())
        return self

    def nearest_to(
        self,
        column: str,
        vector: Sequence[float],
        *,
        metric: str = "cosine",
    ) -> Query[ModelT]:
        """Order vector results by their distance from a query vector.

        Args:
            column: Mapped ``VECTOR`` model column name.
            vector: Query vector whose dimensions match the mapped column.
            metric: One of ``cosine``, ``l2``, ``l1``, or ``inner_product``.

        Returns:
            This query with the nearest-vector ordering first.

        Raises:
            ValueError: If the field is not a vector or the metric is unknown.
        """
        mapper = inspect(self._model)
        mapped_column = mapper.column_attrs.get(column)
        if mapped_column is None or not isinstance(
            mapped_column.columns[0].type,
            VECTOR,
        ):
            message = f"'{column}' is not a mapped pgvector VECTOR column."
            raise ValueError(message)

        methods = {
            "cosine": "cosine_distance",
            "l2": "l2_distance",
            "l1": "l1_distance",
            "inner_product": "max_inner_product",
        }
        method_name = methods.get(metric.casefold())
        if method_name is None:
            message = f"Unsupported vector distance metric: {metric}."
            raise ValueError(message)

        # pgvector adds distance comparator methods to its SQLAlchemy type.
        method = getattr(self._column(column), method_name)
        distance = method(vector)
        self._orderings.insert(0, distance.asc())
        return self

    def limit(self, count: int) -> Query[ModelT]:
        """Set the maximum number of rows returned.

        Args:
            count: Non-negative row limit.

        Returns:
            This query with the limit set.

        Raises:
            TypeError: If ``count`` is not an integer or is a boolean.
            ValueError: If ``count`` is negative.
        """
        self._limit = _non_negative_count(count, name="limit")
        return self

    def offset(self, count: int) -> Query[ModelT]:
        """Set the number of leading rows skipped.

        Args:
            count: Non-negative row offset.

        Returns:
            This query with the offset set.

        Raises:
            TypeError: If ``count`` is not an integer or is a boolean.
            ValueError: If ``count`` is negative.
        """
        self._offset = _non_negative_count(count, name="offset")
        return self

    async def get(self) -> list[ModelT]:
        """Execute the query and return all matching model instances.

        Returns:
            Matching instances in the configured order.
        """
        result = await self._session.scalars(self._statement())
        return list(result.all())

    async def first(self) -> ModelT | None:
        """Execute the query and return its first matching instance.

        Returns:
            The first matching instance, or ``None`` when no row matches.
        """
        statement = self._statement().limit(1)
        result = await self._session.scalars(statement)
        return result.first()

    async def count(self) -> int:
        """Count rows matching the accumulated conditions.

        Returns:
            The number of matching rows, independent of result pagination.
        """
        statement = select(func.count()).select_from(self._model)
        if self._conditions:
            statement = statement.where(and_(*self._conditions))
        result = await self._session.scalar(statement)
        return 0 if result is None else int(result)

    async def exists(self) -> bool:
        """Check whether at least one row matches the conditions.

        Returns:
            ``True`` when a matching row exists.
        """
        statement = select(literal(True)).select_from(self._model).limit(1)
        if self._conditions:
            statement = statement.where(and_(*self._conditions))
        return await self._session.scalar(statement) is not None

    async def update(self, **values: object) -> int:
        """Update matching rows with mapped field values.

        Args:
            **values: Mapped columns and values to assign.

        Returns:
            Number of affected rows reported by PostgreSQL.

        Raises:
            ValueError: If a supplied key is not a mapped column.
        """
        if not values:
            message = "Query update requires at least one mapped value."
            raise ValueError(message)
        for name in values:
            self._column(name)
        self._ensure_unpaginated_write()
        await self._session.flush()
        statement = update(self._model).values(**values)
        if self._conditions:
            statement = statement.where(and_(*self._conditions))
        result = await self._session.execute(statement)
        # SQLAlchemy types the abstract Result without the DML rowcount API.
        cursor_result = cast("CursorResult[Any]", result)
        return cursor_result.rowcount

    async def delete(self) -> int:
        """Delete rows matching the accumulated conditions.

        Returns:
            Number of affected rows reported by PostgreSQL.
        """
        self._ensure_unpaginated_write()
        await self._session.flush()
        statement = delete(self._model)
        if self._conditions:
            statement = statement.where(and_(*self._conditions))
        result = await self._session.execute(statement)
        # PostgreSQL DML returns a CursorResult with an affected-row count.
        cursor_result = cast("CursorResult[Any]", result)
        return cursor_result.rowcount

    def _ensure_unpaginated_write(self) -> None:
        """Reject pagination before issuing a bulk mutation.

        PostgreSQL update and delete statements could otherwise affect more
        rows than the caller selected.
        """
        if self._limit is not None or self._offset is not None:
            message = "Bulk writes do not support pagination."
            raise ValueError(message)

    def _column(self, name: str) -> InstrumentedAttribute[Any]:
        """Return a descriptor after checking the mapped column allowlist.

        Args:
            name: Untrusted field name from application query code.

        Returns:
            The SQLAlchemy descriptor for a mapped column.

        Raises:
            ValueError: If ``name`` is not a mapped column.
        """
        if name not in inspect(self._model).column_attrs:
            message = f"Unknown mapped column '{name}'."
            raise ValueError(message)
        # SQLAlchemy exposes model attributes dynamically through its mapper.
        return cast("InstrumentedAttribute[Any]", getattr(self._model, name))

    def _condition(
        self,
        column_name: str,
        arguments: tuple[object, ...],
    ) -> ColumnElement[bool]:
        """Translate one supported comparison into a bound SQL expression.

        Args:
            column_name: Mapped column used for the comparison.
            arguments: Value or operator and value.

        Returns:
            SQLAlchemy's expression for this comparison.

        Raises:
            TypeError: If the argument count or membership value is invalid.
            ValueError: If the column or operator is not supported.
        """
        operator, value = self._parse_condition(arguments)
        column = self._column(column_name)
        normalized = {"==": "=", "<>": "!="}.get(operator, operator)
        if normalized in {"in", "not_in"}:
            expression = column.in_(self._choices(value))
            return ~expression if normalized == "not_in" else expression
        builder = _OPERATOR_BUILDERS.get(normalized)
        if builder is None:
            message = f"Unsupported query operator: {operator}."
            raise ValueError(message)
        return builder(column, value)

    @staticmethod
    def _parse_condition(arguments: tuple[object, ...]) -> tuple[str, object]:
        """Normalize the one-value and operator/value where signatures.

        Args:
            arguments: Values passed after a mapped column name.

        Returns:
            A normalized operator and its bound value.

        Raises:
            TypeError: If the signature or operator type is invalid.
        """
        match len(arguments):
            case 1:
                return "=", arguments[0]
            case 2:
                raw_operator, value = arguments
                if not isinstance(raw_operator, str):
                    message = "A query operator must be a string."
                    raise TypeError(message)
                return raw_operator.casefold(), value
            case _:
                message = "where() expects a value or an operator and value."
                raise TypeError(message)

    @staticmethod
    def _choices(value: object) -> Iterable[object]:
        """Require a non-string iterable for an IN comparison.

        Args:
            value: Candidate values supplied to an IN comparison.

        Returns:
            The validated iterable of values.

        Raises:
            TypeError: If the value is a string or not iterable.
        """
        if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
            message = "IN comparisons require a non-string iterable."
            raise TypeError(message)
        return cast("Iterable[object]", value)

    def _relationship_loader(self, path: str) -> Load:
        """Build a SQLAlchemy select-in loader for a mapped relation path.

        Args:
            path: Dot-separated relationship names.

        Returns:
            The SQLAlchemy loader option for the relationship path.

        Raises:
            ValueError: If any path segment is not a relationship.
        """
        parts = path.split(".")
        if not path or any(not part for part in parts):
            message = "Relationship paths must contain non-empty names."
            raise ValueError(message)

        parent = cast("type[Model]", self._model)
        loader: Load | None = None
        for part in parts:
            relationships = inspect(parent).relationships
            if part not in relationships:
                message = f"Unknown mapped relationship '{part}'."
                raise ValueError(message)
            attribute = cast(
                "InstrumentedAttribute[Any]",
                getattr(parent, part),
            )
            if loader is None:
                loader = Load(parent).selectinload(attribute)
            else:
                loader = loader.selectinload(attribute)
            parent = cast("type[Model]", relationships[part].mapper.class_)

        # Every non-empty dotted path produced at least one loader above.
        return cast("Load", loader)

    def _statement(self) -> Select[ModelT]:
        """Assemble the current ORM selection without executing it.

        Returns:
            SQLAlchemy's typed SELECT statement for this query.
        """
        statement = select(self._model)
        if self._conditions:
            statement = statement.where(and_(*self._conditions))
        if self._loaders:
            statement = statement.options(*self._loaders)
        if self._orderings:
            statement = statement.order_by(*self._orderings)
        if self._limit is not None:
            statement = statement.limit(self._limit)
        if self._offset is not None:
            statement = statement.offset(self._offset)
        return statement


__all__ = ["Query"]
