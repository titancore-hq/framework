"""Verify bounded transaction retries with the native Database service.

The integration tests assert rollback, retry filtering, and task cancellation
through real SQLite transactions.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

import anyio
import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from titanspan.database import DatabaseServiceProvider
from titanspan.database.exceptions import (
    DatabaseCommitOutcomeUnknownError,
    DatabaseTransactionError,
)
from titanspan.facades.database import DB
from titanspan.foundation import Application

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

_ATTEMPT_LIMIT = 2
_ROOT_TRANSACTION_LEVEL = 1
_SAVEPOINT_LEVEL = 2
_SUCCESSFUL_ATTEMPT = 2


class _SerializationError(Exception):
    """Represent the SQLSTATE used for a serialization retry.
    """  # fmt: skip

    sqlstate = "40001"


class _PostgresDeadlockError(Exception):
    """Represent PostgreSQL's deadlock detected SQLSTATE.
    """  # fmt: skip

    pgcode = "40P01"


class _MySQLDeadlockError(Exception):
    """Represent a MySQL-family deadlock driver error.
    """  # fmt: skip

    errno = 1213


class _SQLiteBusyError(sqlite3.OperationalError):
    """Represent SQLite's busy driver error code.
    """  # fmt: skip

    sqlite_errorcode = sqlite3.SQLITE_BUSY


@pytest.fixture
def application(tmp_path: Path) -> Application:
    """Create an application with a disposable SQLite database.

    Args:
        tmp_path: Temporary application root managed by Pytest.

    Returns:
        An unopened application with the native Database provider.
    """
    return Application(
        base_path=tmp_path,
        config={
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": "database/transaction_retries.sqlite",
                    },
                },
            },
        },
        service_providers=(DatabaseServiceProvider(),),
    )


def _operational_error(
    original: Exception,
    *,
    connection_invalidated: bool = False,
) -> OperationalError:
    """Wrap one driver failure through SQLAlchemy's public exception.

    Args:
        original: Driver exception carrying its transient error code.
        connection_invalidated: Whether SQLAlchemy invalidated its connection.

    Returns:
        A SQLAlchemy operational error with the original driver exception.
    """
    return OperationalError(
        "INSERT",
        {},
        original,
        False,
        connection_invalidated,
    )


async def _create_table() -> None:
    """Create the row table shared by retry and rollback tests.
    """  # fmt: skip
    await DB.statement_async(
        "CREATE TABLE retry_rows (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
    )


async def test_sync_retry_rolls_back_failed_attempt_and_commits_once(
    application: Application,
) -> None:
    """Retry one transient sync failure without duplicating a row or hook.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_table()
        attempted: list[int] = []
        committed: list[int] = []

        def operation() -> int:
            """Insert one row and fail the first attempt transiently.

            Returns:
                The successful attempt number.
            """
            attempt = len(attempted) + 1
            attempted.append(attempt)
            DB.statement(
                "INSERT INTO retry_rows (id, value) VALUES (1, 'sync')",
            )
            DB.after_commit(lambda: committed.append(attempt))
            if attempt == 1:
                raise _operational_error(_SerializationError())
            return attempt

        result = await anyio.to_thread.run_sync(
            lambda: DB.run_transaction(operation, attempts=3),
        )

        assert result == _SUCCESSFUL_ATTEMPT
        assert attempted == [1, 2]
        assert committed == [2]
        assert await DB.table("retry_rows").count_async() == 1


async def test_async_retry_rolls_back_failed_attempt_and_commits_once(
    application: Application,
) -> None:
    """Retry one transient async failure inside task-owned transactions.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_table()
        attempted: list[int] = []
        committed: list[int] = []

        async def operation() -> int:
            """Insert one row and fail the first attempt transiently.

            Returns:
                The successful attempt number.
            """
            attempt = len(attempted) + 1
            attempted.append(attempt)
            await DB.statement_async(
                "INSERT INTO retry_rows (id, value) VALUES (1, 'async')",
            )
            DB.after_commit(lambda: committed.append(attempt))
            if attempt == 1:
                raise _operational_error(_PostgresDeadlockError())
            return attempt

        result = await DB.run_transaction_async(operation, attempts=3)

        assert result == _SUCCESSFUL_ATTEMPT
        assert attempted == [1, 2]
        assert committed == [2]
        assert await DB.table("retry_rows").count_async() == 1


async def test_sync_retry_uses_a_savepoint_inside_an_existing_transaction(
    application: Application,
) -> None:
    """Keep the caller's root transaction while retrying a sync savepoint.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_table()
        attempts: list[int] = []

        def execute_nested() -> tuple[int, tuple[int, ...]]:
            """Retry a nested unit of work within an outer transaction.

            Returns:
                Result and transaction depths observed by each attempt.
            """
            with DB.transaction():
                depths: list[int] = []

                def operation() -> int:
                    """Fail once after recording its nested savepoint depth.
                    """  # fmt: skip
                    attempts.append(len(attempts) + 1)
                    depths.append(DB.transaction_level())
                    if len(attempts) == 1:
                        raise _operational_error(_SerializationError())
                    return len(attempts)

                result = DB.run_transaction(operation, attempts=2)
                assert DB.transaction_level() == _ROOT_TRANSACTION_LEVEL
                return result, tuple(depths)

        result, depths = await anyio.to_thread.run_sync(execute_nested)

        assert result == _SUCCESSFUL_ATTEMPT
        assert depths == (_SAVEPOINT_LEVEL, _SAVEPOINT_LEVEL)
        assert attempts == [1, 2]


async def test_async_retry_uses_a_savepoint_inside_an_existing_transaction(
    application: Application,
) -> None:
    """Keep the caller's root transaction while retrying an async savepoint.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []
        depths: list[int] = []

        async with DB.transaction_async():

            async def operation() -> int:
                """Fail once while observing the async savepoint depth.
                """  # fmt: skip
                attempts.append(len(attempts) + 1)
                depths.append(DB.transaction_level())
                if len(attempts) == 1:
                    raise _operational_error(_PostgresDeadlockError())
                return len(attempts)

            result = await DB.run_transaction_async(operation, attempts=2)
            assert DB.transaction_level() == _ROOT_TRANSACTION_LEVEL

        assert result == _SUCCESSFUL_ATTEMPT
        assert depths == [_SAVEPOINT_LEVEL, _SAVEPOINT_LEVEL]
        assert attempts == [1, 2]


@pytest.mark.parametrize(
    "driver_error",
    [
        _MySQLDeadlockError(),
        _SQLiteBusyError(),
        Exception(1213, "deadlock"),
    ],
)
async def test_retry_recognizes_supported_driver_error_codes(
    application: Application,
    driver_error: Exception,
) -> None:
    """Retry the documented transient SQLSTATE and driver-code families.

    Args:
        application: Isolated SQLite application for this integration test.
        driver_error: Driver failure whose code should allow one retry.
    """
    async with application:
        attempts: list[int] = []

        def operation() -> str:
            """Raise one transient error before returning a value.

            Returns:
                A stable success result after the retry.
            """
            attempts.append(len(attempts) + 1)
            if len(attempts) == 1:
                raise _operational_error(driver_error)
            return "complete"

        result = await anyio.to_thread.run_sync(
            lambda: DB.run_transaction(operation, attempts=2),
        )

        assert result == "complete"
        assert attempts == [1, 2]


async def test_retry_stops_for_nontransient_errors_and_at_attempt_limit(
    application: Application,
) -> None:
    """Stop after a permanent error or the configured retry bound.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        permanent_attempts: list[int] = []

        def permanent_failure() -> None:
            """Raise a constraint error that must not be retried.
            """  # fmt: skip
            permanent_attempts.append(1)
            statement = "INSERT"
            raise IntegrityError(statement, {}, ValueError("duplicate"))

        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(
                    permanent_failure,
                    attempts=5,
                ),
            )
        assert permanent_attempts == [1]

        retry_attempts: list[int] = []

        def repeated_transient_failure() -> None:
            """Raise a retryable error on every bounded attempt.
            """  # fmt: skip
            retry_attempts.append(1)
            raise _operational_error(_SerializationError())

        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(
                    repeated_transient_failure,
                    attempts=2,
                ),
            )
        assert len(retry_attempts) == _ATTEMPT_LIMIT


async def test_retry_does_not_replay_committed_callback_failures(
    application: Application,
) -> None:
    """Keep a committed result when a post-commit retryable error is raised.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        await _create_table()
        attempts: list[int] = []

        def operation() -> None:
            """Insert once and fail from its after-commit callback.
            """  # fmt: skip
            attempts.append(1)
            DB.statement(
                "INSERT INTO retry_rows (id, value) VALUES (1, 'committed')",
            )

            def fail_after_commit() -> None:
                """Raise a transient-looking error after durable commit.
                """  # fmt: skip
                raise _operational_error(_SerializationError())

            DB.after_commit(fail_after_commit)

        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(operation, attempts=3),
            )

        assert attempts == [1]
        assert await DB.table("retry_rows").count_async() == 1


async def test_retry_does_not_replay_invalidated_connections(
    application: Application,
) -> None:
    """Avoid retrying when SQLAlchemy cannot confirm a connection is valid.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []

        def operation() -> None:
            """Raise one invalidated transient-looking driver failure.
            """  # fmt: skip
            attempts.append(1)
            raise _operational_error(
                _SerializationError(),
                connection_invalidated=True,
            )

        with pytest.raises(DatabaseTransactionError):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(operation, attempts=3),
            )

        assert attempts == [1]


async def test_retry_does_not_replay_uncertain_commit_errors(
    application: Application,
) -> None:
    """Never replay work labeled with an uncertain commit outcome.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []
        unknown_commit = DatabaseCommitOutcomeUnknownError(
            _operational_error(_SerializationError()),
        )

        def operation() -> None:
            """Raise an uncertain outcome carrying a transient DBAPI error.
            """  # fmt: skip
            attempts.append(1)
            raise unknown_commit

        with pytest.raises(DatabaseCommitOutcomeUnknownError):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(operation, attempts=3),
            )

        assert attempts == [1]


async def test_retry_does_not_select_one_cause_from_an_exception_group(
    application: Application,
) -> None:
    """Avoid retrying a grouped failure containing one transient driver error.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []
        grouped_error = ExceptionGroup(
            "multiple operation failures",
            [_operational_error(_SerializationError())],
        )

        def operation() -> None:
            """Raise a grouped error after recording the single execution.
            """  # fmt: skip
            attempts.append(1)
            raise grouped_error

        with pytest.raises(ExceptionGroup):
            await anyio.to_thread.run_sync(
                lambda: DB.run_transaction(operation, attempts=3),
            )

        assert attempts == [1]


async def test_async_transaction_retry_propagates_cancellation(
    application: Application,
) -> None:
    """Propagate task cancellation without starting another attempt.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []
        cancelled_error = anyio.get_cancelled_exc_class()

        async def cancel_operation() -> None:
            """Raise task cancellation from the transaction callback.
            """  # fmt: skip
            attempts.append(1)
            raise cancelled_error

        with pytest.raises(cancelled_error):
            await DB.run_transaction_async(cancel_operation, attempts=3)
        assert attempts == [1]


async def test_transaction_retry_requires_a_small_positive_attempt_count(
    application: Application,
) -> None:
    """Reject invalid retry bounds before invoking an operation.

    Args:
        application: Isolated SQLite application for this integration test.
    """
    async with application:
        attempts: list[int] = []

        def operation() -> None:
            """Record accidental execution of an invalid retry request.
            """  # fmt: skip
            attempts.append(1)

        for count in (0, -1, True, 11):
            with pytest.raises(ValueError, match="attempt"):
                DB.run_transaction(operation, attempts=count)
        assert not attempts
