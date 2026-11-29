"""Benchmark SQLAlchemy database operations on deterministic SQLite data.

These informational workloads isolate the backend Titanspan delegates. They
exclude application startup, enforce no timing thresholds, and record no
machine-specific performance claims.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, cast

import pytest
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
)

from titanspan.facades.database import DB
from titanspan.foundation import Application

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence
    from pathlib import Path

    from pytest_benchmark.fixture import BenchmarkFixture
    from sqlalchemy.engine import Engine
    from sqlalchemy.ext.asyncio import AsyncEngine

    from titanspan.contracts.database import DatabaseQueryBuilder

_RECORD_COUNT = 2_000
_PARENT_COUNT = 100
_CHILDREN_PER_PARENT = 5
_PAGE_SIZE = 100
_PAGE_OFFSET = 1_000
_STREAM_BATCH_SIZE = 128
_WRITE_BATCH_SIZE = 256
_WRITE_ID_START = 1_000_000
_ASYNC_TASK_COUNT = 4
_QUERIES_PER_TASK = 50
_MINIMUM_SCORE = 20
_HYDRATION_RECORD_LIMIT = 500
_EXPECTED_ASYNC_SCORE_TOTAL = 300


class _BenchmarkFixture(Protocol):
    """Describe the pytest-benchmark methods used by these workloads.

    The plugin exposes dynamically provided fixture methods.
    """

    extra_info: dict[str, object]

    def __call__(
        self,
        target: Callable[..., object],
        *args: object,
        **kwargs: object,
    ) -> object:
        """Measure a callable with the provided arguments.

        Args:
            target: Operation repeated for timing samples.
            *args: Positional arguments supplied to the operation.
            **kwargs: Keyword arguments supplied to the operation.

        Returns:
            The final value returned by the measured operation.
        """
        ...

    def pedantic(
        self,
        target: Callable[[], object],
        *,
        setup: Callable[[], None],
        rounds: int,
        iterations: int,
    ) -> object:
        """Measure fixed rounds with setup outside the timed operation.

        Args:
            target: Zero-argument operation repeated for timing samples.
            setup: Callback that prepares each sample before timing starts.
            rounds: Number of samples to collect.
            iterations: Number of target calls per sample.

        Returns:
            The final value returned by the measured operation.
        """
        ...


class _BenchmarkBase(DeclarativeBase):
    """Own the ORM metadata used by database benchmark workloads.

    Benchmark tables stay isolated from application and migration metadata.
    """

    metadata = MetaData()


class _BenchmarkRecord(_BenchmarkBase):
    """Represent indexed scalar rows for read workload comparisons.

    The benchmark fixture seeds a deterministic category and score per row.
    """

    __tablename__ = "benchmark_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(24), index=True)
    score: Mapped[int] = mapped_column(Integer)


class _BenchmarkParent(_BenchmarkBase):
    """Represent parents in the eager-loading workload graph.

    Each parent has a fixed number of mapped child rows.
    """

    __tablename__ = "benchmark_parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32))
    children: Mapped[list[_BenchmarkChild]] = relationship(
        back_populates="parent",
    )


class _BenchmarkChild(_BenchmarkBase):
    """Represent children loaded through a mapped collection.

    The benchmark graph keeps each child associated with one parent row.
    """

    __tablename__ = "benchmark_children"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("benchmark_parents.id"),
        index=True,
    )
    label: Mapped[str] = mapped_column(String(32))
    parent: Mapped[_BenchmarkParent] = relationship(
        back_populates="children",
    )


_BENCHMARK_WRITES = Table(
    "benchmark_writes",
    _BenchmarkBase.metadata,
    Column("id", Integer, primary_key=True),
    Column("value", Integer, nullable=False),
    Column("label", String(24), nullable=False),
)
_BENCHMARK_UPSERTS = Table(
    "benchmark_upserts",
    _BenchmarkBase.metadata,
    Column("id", Integer, primary_key=True),
    Column("value", Integer, nullable=False),
    Column("label", String(24), nullable=False),
)


@dataclass(frozen=True, slots=True)
class _SQLiteWorkload:
    """Hold a seeded engine and path shared by one benchmark case.

    Attributes:
        engine: Synchronous SQLite engine with deterministic fixture rows.
        path: Database file shared by the async concurrency workload.
    """

    engine: Engine
    path: Path


@pytest.fixture
def sqlite_workload(tmp_path: Path) -> Iterator[_SQLiteWorkload]:
    """Create one indexed SQLite file and seed fixed benchmark tables.

    Args:
        tmp_path: Isolated directory owned by this benchmark invocation.

    Yields:
        A synchronous engine and its file path for the measured workload.
    """
    path = tmp_path / "database-benchmark.sqlite"
    engine = create_engine(f"sqlite:///{path}")
    _BenchmarkBase.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            insert(_BenchmarkRecord),
            [
                {
                    "id": index + 1,
                    "category": f"group-{index % 8}",
                    "score": index % 97,
                }
                for index in range(_RECORD_COUNT)
            ],
        )
        connection.execute(
            insert(_BenchmarkParent),
            [
                {"id": index + 1, "name": f"parent-{index}"}
                for index in range(_PARENT_COUNT)
            ],
        )
        connection.execute(
            insert(_BenchmarkChild),
            [
                {
                    "id": parent * _CHILDREN_PER_PARENT + child + 1,
                    "parent_id": parent + 1,
                    "label": f"child-{parent}-{child}",
                }
                for parent in range(_PARENT_COUNT)
                for child in range(_CHILDREN_PER_PARENT)
            ],
        )
        connection.execute(
            insert(_BENCHMARK_UPSERTS),
            [
                {
                    "id": index + 1,
                    "value": index,
                    "label": f"upsert-{index}",
                }
                for index in range(_WRITE_BATCH_SIZE)
            ],
        )
    try:
        yield _SQLiteWorkload(engine=engine, path=path)
    finally:
        engine.dispose()


def _construct_query() -> DatabaseQueryBuilder:
    """Build a fluent query through the native Database facade.

    Returns:
        A builder with selected columns, bound predicates, ordering, and limit.
    """
    return (
        DB.table("benchmark_records")
        .select("id", "score")
        .where("category", "group-3")
        .where("score", ">=", _MINIMUM_SCORE)
        .order_by("score", descending=True)
        .order_by("id")
        .limit(_PAGE_SIZE)
    )


def _hydrate_records(engine: Engine) -> int:
    """Hydrate a fixed ORM page and consume mapped scalar attributes.

    Args:
        engine: Seeded SQLite engine owned by one benchmark fixture.

    Returns:
        The sum of scores from the hydrated page.
    """
    with Session(engine) as session:
        records = session.scalars(
            select(_BenchmarkRecord)
            .where(_BenchmarkRecord.id <= _HYDRATION_RECORD_LIMIT)
            .order_by(_BenchmarkRecord.id),
        ).all()
        return sum(record.score for record in records)


def _insert_values(start_id: int) -> list[dict[str, object]]:
    """Prepare deterministic bulk-insert rows outside timed work.

    Args:
        start_id: Unique first key assigned to the sample's batch.

    Returns:
        Fixed row values passed to SQLAlchemy Core.
    """
    return [
        {
            "id": start_id + index,
            "value": index,
            "label": f"bulk-{index}",
        }
        for index in range(_WRITE_BATCH_SIZE)
    ]


def _insert_batch(
    engine: Engine,
    values: Sequence[Mapping[str, object]],
) -> int:
    """Insert one deterministic Core batch in a single transaction.

    Args:
        engine: Seeded SQLite engine owned by one benchmark fixture.
        values: Prepared row values for this timed sample.

    Returns:
        The number of rows accepted by SQLite.
    """
    with engine.begin() as connection:
        result = connection.execute(insert(_BENCHMARK_WRITES), values)
        return result.rowcount


def _upsert_batch(
    engine: Engine,
    values: Sequence[Mapping[str, object]],
) -> int:
    """Update a fixed set of existing rows using SQLite native upsert.

    Args:
        engine: Seeded SQLite engine with the conflict keys already present.
        values: Prepared values for the conflict-update workload.

    Returns:
        The number of rows reported as changed by SQLite.
    """
    statement = sqlite_insert(_BENCHMARK_UPSERTS).values(values)
    statement = statement.on_conflict_do_update(
        index_elements=[_BENCHMARK_UPSERTS.c.id],
        set_={
            "value": statement.excluded.value,
            "label": statement.excluded.label,
        },
    )
    with engine.begin() as connection:
        result = connection.execute(statement)
        return result.rowcount


def _eager_load_graph(engine: Engine) -> int:
    """Select parents and their children with one select-in eager load.

    Args:
        engine: Seeded SQLite engine containing the fixed object graph.

    Returns:
        The number of children available without issuing lazy loads.
    """
    with Session(engine) as session:
        parents = session.scalars(
            select(_BenchmarkParent)
            .options(selectinload(_BenchmarkParent.children))
            .order_by(_BenchmarkParent.id),
        ).all()
        return sum(len(parent.children) for parent in parents)


def _stream_records(engine: Engine) -> int:
    """Consume a bounded result cursor in fixed-size partitions.

    Args:
        engine: Seeded SQLite engine with the full record workload.

    Returns:
        The number of rows consumed before the cursor closes.
    """
    with engine.connect() as connection:
        result = connection.execution_options(stream_results=True).execute(
            select(_BenchmarkRecord.id).order_by(_BenchmarkRecord.id),
        )
        try:
            return sum(1 for _ in result.yield_per(_STREAM_BATCH_SIZE))
        finally:
            result.close()


def _offset_page(engine: Engine) -> int:
    """Read one deterministic page after a fixed offset.

    Args:
        engine: Seeded SQLite engine with ordered primary keys.

    Returns:
        The sum of identifiers in the selected page.
    """
    with engine.connect() as connection:
        rows = connection.execute(
            select(_BenchmarkRecord.id)
            .order_by(_BenchmarkRecord.id)
            .offset(_PAGE_OFFSET)
            .limit(_PAGE_SIZE),
        )
        return sum(row.id for row in rows)


def _keyset_page(engine: Engine) -> int:
    """Read a page following the last primary key from the prior page.

    Args:
        engine: Seeded SQLite engine with ordered primary keys.

    Returns:
        The sum of identifiers in the selected page.
    """
    with engine.connect() as connection:
        rows = connection.execute(
            select(_BenchmarkRecord.id)
            .where(_BenchmarkRecord.id > _PAGE_OFFSET)
            .order_by(_BenchmarkRecord.id)
            .limit(_PAGE_SIZE),
        )
        return sum(row.id for row in rows)


async def _read_concurrently(engine: AsyncEngine) -> int:
    """Run fixed independent reads through task-owned async connections.

    Args:
        engine: Async SQLite engine connected to the seeded workload file.

    Returns:
        The deterministic sum of values read by all tasks.
    """

    async def read_task(task_index: int) -> int:
        """Read one indexed record repeatedly on an owned connection.

        Args:
            task_index: Zero-based task identifier selecting a record.

        Returns:
            The repeated sum for this task's selected record.
        """
        identifier = task_index + 1
        async with engine.connect() as connection:
            value = 0
            for _ in range(_QUERIES_PER_TASK):
                result = await connection.execute(
                    select(_BenchmarkRecord.score).where(
                        _BenchmarkRecord.id == identifier,
                    ),
                )
                value += result.scalar_one()
            return value

    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(read_task(index))
            for index in range(_ASYNC_TASK_COUNT)
        ]
    return sum(task.result() for task in tasks)


def _run_concurrent_reads(engine: AsyncEngine, runner: asyncio.Runner) -> int:
    """Measure one bounded async workload on a persistent event loop.

    Args:
        engine: Async SQLite engine shared by independent task connections.
        runner: Event-loop owner reused across benchmark samples.

    Returns:
        The result from the concurrent read operation.
    """
    return runner.run(_read_concurrently(engine))


@pytest.mark.benchmark
@pytest.mark.anyio
async def test_database_query_construction(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure native query composition without executing database I/O.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and file path.
    """
    application = Application(
        base_path=sqlite_workload.path.parent,
        config={
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": str(sqlite_workload.path),
                    },
                },
            },
        },
    )
    measure = cast("_BenchmarkFixture", benchmark)
    async with application:
        measure.extra_info.update(
            {
                "backend": "Titanspan Database over SQLAlchemy Core",
                "data_rows": _RECORD_COUNT,
            },
        )
        measure(_construct_query)


@pytest.mark.benchmark
def test_database_model_hydration(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure ORM hydration for a stable 500-row query result.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    measure.extra_info.update(
        {"backend": "SQLite", "rows_hydrated": _HYDRATION_RECORD_LIMIT},
    )
    measure(_hydrate_records, sqlite_workload.engine)


@pytest.mark.benchmark
def test_database_bulk_insert(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure one 256-row executemany batch with cleanup outside timing.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    next_id = [_WRITE_ID_START]
    prepared_values: list[dict[str, object]] = []

    def prepare() -> None:
        """Prepare non-overlapping keys before the timed insert operation.

        Returns:
            Nothing; the closure advances its next key range.
        """
        prepared_values[:] = _insert_values(next_id[0])
        next_id[0] += _WRITE_BATCH_SIZE

    def write() -> int:
        """Write one batch using the key range prepared for this sample.

        Returns:
            Number of rows inserted through the Core executemany path.
        """
        return _insert_batch(sqlite_workload.engine, prepared_values)

    result = cast(
        "int",
        measure.pedantic(
            write,
            setup=prepare,
            rounds=5,
            iterations=1,
        ),
    )
    measure.extra_info.update(
        {"backend": "SQLite", "batch_rows": _WRITE_BATCH_SIZE},
    )
    assert result == _WRITE_BATCH_SIZE


@pytest.mark.benchmark
def test_database_bulk_upsert(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure a native conflict-update batch over existing keys.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    values = [
        {
            "id": index + 1,
            "value": index + 1,
            "label": f"updated-{index}",
        }
        for index in range(_WRITE_BATCH_SIZE)
    ]
    measure.extra_info.update(
        {"backend": "SQLite", "upsert_rows": _WRITE_BATCH_SIZE},
    )
    measure(_upsert_batch, sqlite_workload.engine, values)


@pytest.mark.benchmark
def test_database_eager_loading(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure select-in eager loading for 100 parents and 500 children.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    measure.extra_info.update(
        {
            "backend": "SQLite",
            "parents": _PARENT_COUNT,
            "children": _PARENT_COUNT * _CHILDREN_PER_PARENT,
        },
    )
    measure(_eager_load_graph, sqlite_workload.engine)


@pytest.mark.benchmark
def test_database_streaming(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure bounded cursor consumption over 2,000 ordered rows.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    measure.extra_info.update(
        {
            "backend": "SQLite",
            "rows": _RECORD_COUNT,
            "partition_rows": _STREAM_BATCH_SIZE,
        },
    )
    measure(_stream_records, sqlite_workload.engine)


@pytest.mark.benchmark
def test_database_offset_pagination(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure a bounded page following a fixed offset.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    measure.extra_info.update(
        {"backend": "SQLite", "offset": _PAGE_OFFSET, "limit": _PAGE_SIZE},
    )
    measure(_offset_page, sqlite_workload.engine)


@pytest.mark.benchmark
def test_database_keyset_pagination(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure a primary-key cursor page after a fixed key.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and owning engine.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    measure.extra_info.update(
        {"backend": "SQLite", "after_id": _PAGE_OFFSET, "limit": _PAGE_SIZE},
    )
    measure(_keyset_page, sqlite_workload.engine)


@pytest.mark.benchmark
def test_database_concurrent_async_reads(
    benchmark: BenchmarkFixture,
    sqlite_workload: _SQLiteWorkload,
) -> None:
    """Measure 200 async reads across four independently owned connections.

    Args:
        benchmark: Fixture that records informational timing samples.
        sqlite_workload: Seeded local SQLite database and shared file path.
    """
    measure = cast("_BenchmarkFixture", benchmark)
    url = f"sqlite+aiosqlite:///{sqlite_workload.path.as_posix()}"
    engine = create_async_engine(url)
    with asyncio.Runner() as runner:
        try:
            actual = cast(
                "int",
                measure(
                    _run_concurrent_reads,
                    engine,
                    runner,
                ),
            )
        finally:
            runner.run(engine.dispose())
    measure.extra_info.update(
        {
            "backend": "SQLite with aiosqlite",
            "concurrent_tasks": _ASYNC_TASK_COUNT,
            "queries_per_task": _QUERIES_PER_TASK,
        },
    )
    assert actual == _EXPECTED_ASYNC_SCORE_TOTAL
