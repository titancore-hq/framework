"""Verify the database adapter's public fluent API in isolation.

The mocked SQLAlchemy session captures generated statements without requiring
PostgreSQL for unit-level behavior.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession
from tests.fixtures.database_models import Article

from titancore.database import Database, DatabaseSession, Model, Query

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytestmark = pytest.mark.unit
RESULT_COUNT = 3
UPDATED_ROWS = 2
CALL_COUNT = 2
OFFSET_VALUE = 4
EXPECTED_FLUSHES = 4
ABORT_MESSAGE = "abort unit of work"

_INVALID_QUERY_OPERATIONS: dict[
    str,
    Callable[[Query[Article]], object],
] = {
    "missing_column": lambda query: query.where("missing", 1),
    "unknown_operator": lambda query: query.where(
        "title",
        "raw SQL",
        "1=1",
    ),
    "missing_value": lambda query: query.where("title"),
    "missing_order_column": lambda query: query.order_by("missing"),
    "invalid_order_direction": lambda query: query.order_by(
        "title",
        "sideways",
    ),
    "non_string_direction": lambda query: query.order_by(
        "title",
        cast("str", None),
    ),
    "non_string_operator": lambda query: query.where(
        "title",
        cast("str", None),
        "draft",
    ),
    "negative_limit": lambda query: query.limit(-1),
    "negative_offset": lambda query: query.offset(-1),
    "column_as_relation": lambda query: query.with_relations("title"),
    "empty_relation_path": lambda query: query.with_relations(""),
    "non_iterable_in_values": lambda query: query.where("id", "in", 1),
    "string_in_values": lambda query: query.where("id", "in", "1,2"),
    "non_vector_nearest_column": lambda query: query.nearest_to(
        "title",
        [0.0, 1.0, 2.0],
    ),
    "unsupported_vector_metric": lambda query: query.nearest_to(
        "embedding",
        [0.0, 1.0, 2.0],
        metric="unsupported",
    ),
    "invalid_limit_type": lambda query: query.limit(cast("int", 1.5)),
    "invalid_offset_type": lambda query: query.offset(cast("int", 1.5)),
    "boolean_limit": lambda query: query.limit(cast("int", True)),
}


def _session_mock() -> tuple[AsyncSession, AsyncMock]:
    """Build an async session double with SQLAlchemy's public spec.

    Returns:
        The narrowed session double and its configurable mock object.
    """
    mocked = AsyncMock(spec=AsyncSession)
    return cast("AsyncSession", mocked), mocked


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://testuser@localhost/app",
        "postgresql+psycopg://testuser@localhost/app",
        "postgres://testuser@localhost/app",
    ],
)
def test_database_normalizes_postgresql_urls_for_psycopg(
    url: str,
    tmp_path: Path,
) -> None:
    """Use the required Psycopg 3 dialect for every accepted URL.

    Alembic receives the same normalized URL and Titancore metadata.
    """
    database = Database(url)
    config = database.migration_config(script_location=tmp_path)

    assert config.get_main_option("sqlalchemy.url") == (
        "postgresql+psycopg://testuser@localhost/app"
    )
    assert config.get_main_option("script_location") == str(tmp_path)
    assert config.attributes["target_metadata"] is Model.metadata


@pytest.mark.parametrize(
    "url",
    [
        "sqlite+aiosqlite:///app.db",
        "postgresql+asyncpg://localhost/app",
        "mysql+aiomysql://localhost/app",
    ],
)
def test_database_rejects_other_engines_and_drivers(url: str) -> None:
    """Reject databases outside the PostgreSQL and Psycopg 3 boundary.

    Driver selection stays explicit instead of falling back to another ORM
    dialect.
    """
    with pytest.raises(ValueError, match=r"PostgreSQL.*Psycopg"):
        Database(url)


def test_database_rejects_malformed_connection_urls() -> None:
    """Report malformed configuration as a PostgreSQL URL error.

    SQLAlchemy URL parser errors do not escape the framework boundary.
    """
    with pytest.raises(ValueError, match=r"valid PostgreSQL URL"):
        Database("this is not a URL")


def test_migration_config_preserves_percent_encoded_credentials(
    tmp_path: Path,
) -> None:
    """Escape URL interpolation without corrupting encoded credentials.

    Alembic's config parser reserves percent signs for interpolation syntax.
    """
    username = "testuser"
    password = "p" + "%25" + "ass"
    url = f"postgresql://{username}:{password}@localhost/app"
    database = Database(url)

    config = database.migration_config(script_location=tmp_path)

    assert config.get_main_option("sqlalchemy.url") == (
        f"postgresql+psycopg://{username}:{password}@localhost/app"
    )


@pytest.mark.anyio
async def test_fluent_query_executes_parameterized_vector_model_select() -> (
    None
):
    """Translate Eloquent-style filters into a bound SQLAlchemy statement.

    SQLAlchemy compiles the PostgreSQL expression and owns query execution.
    """
    raw_session, mocked = _session_mock()
    scalar_result = Mock()
    article = Article()
    scalar_result.all.return_value = [article]
    mocked.scalars.return_value = scalar_result
    session = DatabaseSession(raw_session)

    result = await (
        session.query(Article)
        .where("title", "ilike", "%vector%")
        .where("id", "in", [1, 2])
        .order_by("title", "desc")
        .limit(4)
        .get()
    )

    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert result == [article]
    assert "ILIKE" in str(compiled)
    assert "articles.id IN" in str(compiled)
    assert "%vector%" not in str(compiled)
    assert "%vector%" in compiled.params.values()


@pytest.mark.anyio
async def test_or_where_groups_prior_filters_before_later_conditions() -> None:
    """Keep fluent OR filters grouped when more AND filters follow.

    The generated expression reflects ``(first OR second) AND third``.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(all=Mock(return_value=[]))
    session = DatabaseSession(raw_session)

    await (
        session.query(Article)
        .where("id", 1)
        .or_where("title", "Draft")
        .where("author_id", 7)
        .get()
    )

    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert " OR " in sql
    assert " AND " in sql
    assert sql.index(" OR ") < sql.index(" AND ")


@pytest.mark.anyio
async def test_query_eager_loads_nested_relations_and_applies_offset() -> None:
    """Translate relation paths and pagination into ORM loader options.

    The async session receives a SQLAlchemy select with eager loading enabled.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(all=Mock(return_value=[]))
    session = DatabaseSession(raw_session)

    await (
        session.query(Article).with_relations(
            "author.articles").offset(4).get()
    )

    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "OFFSET" in str(compiled)
    assert compiled.params["param_1"] == OFFSET_VALUE


@pytest.mark.parametrize(
    ("metric", "operator"),
    [
        ("cosine", "<=>"),
        ("l2", "<->"),
        ("l1", "<+>"),
        ("inner_product", "<#>"),
    ],
)
@pytest.mark.anyio
async def test_nearest_to_uses_pgvector_distance_operators(
    metric: str,
    operator: str,
) -> None:
    """Compile the supported nearest-neighbor metrics through pgvector.

    The distance operators and vector parameter stay owned by pgvector-python.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(all=Mock(return_value=[]))

    await (
        DatabaseSession(raw_session)
        .query(Article)
        .nearest_to("embedding", [0.1, 0.2, 0.3], metric=metric)
        .get()
    )

    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert operator in str(compiled)


@pytest.mark.anyio
async def test_query_terminals_return_none_and_zero_for_empty_results() -> None:
    """Represent an empty selection consistently for first, count, and exists.

    Empty result values are normalized at the fluent API boundary.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(first=Mock(return_value=None))
    mocked.scalar.side_effect = [None, None]
    session = DatabaseSession(raw_session)
    query = session.query(Article).where("author_id", 999)

    assert await query.first() is None
    assert await query.count() == 0
    assert not await query.exists()


@pytest.mark.anyio
async def test_session_model_helpers_delegate_to_async_session() -> None:
    """Expose create, save, find, delete, and flush through the session facade.

    SQLAlchemy retains ownership of identity tracking and unit-of-work writes.
    """
    raw_session, mocked = _session_mock()
    article = Article()
    mocked.merge.return_value = article
    mocked.get.return_value = article
    session = DatabaseSession(raw_session)

    created = await session.create(Article, title="new")
    saved = await session.save(article)
    found = await session.find(Article, 7)
    await session.delete(article)
    await session.flush()

    assert isinstance(created, Article)
    assert saved is article
    assert found is article
    mocked.add.assert_called_once_with(created)
    mocked.merge.assert_awaited_once_with(article)
    mocked.get.assert_awaited_once_with(Article, 7)
    mocked.delete.assert_awaited_once_with(article)
    assert mocked.flush.await_count == EXPECTED_FLUSHES


def test_database_session_exposes_model_and_where_entry_points() -> None:
    """Start Eloquent-shaped builders without bypassing SQLAlchemy sessions.

    Both entry points should return the same framework query abstraction.
    """
    raw_session, _ = _session_mock()
    session = DatabaseSession(raw_session)

    assert isinstance(session.query(Article), Query)
    assert isinstance(session.where(Article, "title", "Draft"), Query)


@pytest.mark.anyio
async def test_database_session_commits_rolls_back_and_disposes() -> None:
    """Commit successful unit-of-work blocks and reject reuse after disposal.

    A raised application error is passed through after rollback.
    """
    database = Database("postgresql://testuser@localhost/app")

    async with database.session() as session:
        assert isinstance(session, DatabaseSession)

    with pytest.raises(RuntimeError, match="abort unit of work"):
        await _raise_in_session(database)

    await database.dispose()
    await database.dispose()
    with pytest.raises(RuntimeError, match="disposed"):
        async with database.session():
            pass


async def _raise_in_session(database: Database) -> None:
    """Raise inside a database context so rollback is exercised.

    Args:
        database: Database whose active unit of work should be rolled back.
    """
    async with database.session():
        raise RuntimeError(ABORT_MESSAGE)


@pytest.mark.parametrize(
    ("column", "operator", "value", "sql_part"),
    [
        ("id", "!=", 1, "articles.id !="),
        ("id", "<", 1, "articles.id <"),
        ("id", "<=", 1, "articles.id <="),
        ("id", ">", 1, "articles.id >"),
        ("id", ">=", 1, "articles.id >="),
        ("id", "not_in", [1, 2], "articles.id NOT IN"),
        ("title", "like", "%draft%", "articles.title LIKE"),
        ("title", "is", None, "articles.title IS NULL"),
        ("title", "is_not", None, "articles.title IS NOT NULL"),
    ],
)
@pytest.mark.anyio
async def test_where_supports_safe_comparison_operators(
    column: str,
    operator: str,
    value: object,
    sql_part: str,
) -> None:
    """Map the bounded comparison vocabulary to SQLAlchemy expressions.

    Values remain bound parameters and identifiers come from mapped columns.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(all=Mock(return_value=[]))
    session = DatabaseSession(raw_session)

    await session.query(Article).where(column, operator, value).get()

    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert sql_part in str(compiled)


@pytest.mark.anyio
async def test_query_aggregates_and_mutations_delegate_to_session() -> None:
    """Expose common Eloquent-like terminals through AsyncSession methods.

    Result values come directly from SQLAlchemy's public async session API.
    """
    raw_session, mocked = _session_mock()
    mocked.scalar.side_effect = [3, True, 9]
    execute_result = Mock(rowcount=2)
    mocked.execute.return_value = execute_result
    session = DatabaseSession(raw_session)
    query = session.query(Article).where("author_id", 5)

    assert await query.count() == RESULT_COUNT
    assert await query.exists()
    assert await query.update(title="Updated") == UPDATED_ROWS
    assert await query.delete() == UPDATED_ROWS

    assert mocked.scalar.await_count == CALL_COUNT
    assert mocked.execute.await_count == CALL_COUNT


@pytest.mark.anyio
async def test_unfiltered_or_query_and_aggregate_operations() -> None:
    """Allow a first OR filter and unfiltered bulk query operations.

    The explicit query root can count or update all rows by application choice.
    """
    raw_session, mocked = _session_mock()
    mocked.scalars.return_value = Mock(all=Mock(return_value=[]))
    mocked.scalar.side_effect = [RESULT_COUNT, True]
    mocked.execute.return_value = Mock(rowcount=UPDATED_ROWS)
    session = DatabaseSession(raw_session)

    await session.query(Article).or_where("title", "Draft").get()
    statement = mocked.scalars.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert " OR " not in str(compiled)

    query = session.query(Article)
    assert await query.count() == RESULT_COUNT
    assert await query.exists()
    assert await query.update(title="All updated") == UPDATED_ROWS


@pytest.mark.parametrize(
    ("values", "message"),
    [({}, "at least one mapped value"), ({"missing": "value"}, "Unknown")],
)
@pytest.mark.anyio
async def test_update_rejects_empty_or_unmapped_values(
    values: dict[str, object],
    message: str,
) -> None:
    """Prevent empty updates and unknown SQL identifiers.

    Invalid values fail before SQLAlchemy executes a statement.
    """
    raw_session, mocked = _session_mock()
    query = DatabaseSession(raw_session).query(Article)

    with pytest.raises(ValueError, match=message):
        await query.update(**values)

    mocked.execute.assert_not_awaited()


@pytest.mark.anyio
async def test_bulk_writes_reject_pagination() -> None:
    """Reject writes that would silently ignore row selection limits.

    Neither mutation may reach the database.
    """
    raw_session, mocked = _session_mock()
    session = DatabaseSession(raw_session)
    with pytest.raises(ValueError, match="pagination"):
        await session.query(Article).limit(1).delete()
    with pytest.raises(ValueError, match="pagination"):
        await session.query(Article).offset(1).update(title="Updated")
    mocked.execute.assert_not_awaited()


@pytest.mark.parametrize(
    "operation",
    list(_INVALID_QUERY_OPERATIONS),
)
def test_query_rejects_invalid_identifiers_operators_and_bounds(
    operation: str,
) -> None:
    """Reject malformed builder input before SQL reaches the driver.

    Dynamic identifiers are looked up only among mapped columns and relations.
    """
    raw_session, _ = _session_mock()
    query = DatabaseSession(raw_session).query(Article)

    with pytest.raises((TypeError, ValueError)):
        _INVALID_QUERY_OPERATIONS[operation](query)
