"""Verify persistence error classification for supported dialects.

The tests use driver-shaped exceptions without opening external services.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy.exc import IntegrityError

from titanspan.database._persistence import is_unique_constraint_violation

pytestmark = pytest.mark.unit
_MYSQL_DUPLICATE_ENTRY_CODE = 1062
_MYSQL_SYNTAX_ERROR_CODE = 1064


class _PostgreSQLConstraintError(Exception):
    """Represent a PostgreSQL unique error with driver-specific code fields.

    Tests cover both attributes exposed by supported PostgreSQL drivers.
    """

    def __init__(
        self,
        *,
        sqlstate: str | None = None,
        pgcode: str | None = None,
    ) -> None:
        """Store PostgreSQL code attributes on one driver-shaped exception.

        Args:
            sqlstate: Optional psycopg SQLSTATE value.
            pgcode: Optional legacy PostgreSQL driver code value.
        """
        super().__init__("unique constraint violation")
        self.sqlstate = sqlstate
        self.pgcode = pgcode


def test_classify_sqlite_unique_constraint_from_driver_error() -> None:
    """Recognize SQLite's native unique constraint error code.

    The classifier must retain the behavior previously used by Model helpers.
    """
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("CREATE TABLE records (value TEXT UNIQUE)")
        connection.execute("INSERT INTO records VALUES ('duplicate')")

        with pytest.raises(sqlite3.IntegrityError) as raised:
            connection.execute("INSERT INTO records VALUES ('duplicate')")

        error = IntegrityError("INSERT INTO records", {}, raised.value)
        assert is_unique_constraint_violation(error)


@pytest.mark.parametrize(
    ("sqlstate", "pgcode"),
    [
        ("23505", None),
        (None, "23505"),
    ],
)
def test_classify_postgresql_unique_constraint_codes(
    sqlstate: str | None,
    pgcode: str | None,
) -> None:
    """Recognize both psycopg unique-violation code attributes.

    Args:
        sqlstate: PostgreSQL SQLSTATE field, when provided.
        pgcode: PostgreSQL driver code field, when provided.
    """
    original = _PostgreSQLConstraintError(
        sqlstate=sqlstate,
        pgcode=pgcode,
    )
    error = IntegrityError("INSERT INTO records", {}, original)
    assert is_unique_constraint_violation(error)


def test_classify_mysql_duplicate_entry_error_code() -> None:
    """Recognize MySQL's duplicate-entry driver code.

    Returns:
        ``None`` after asserting the driver's duplicate code is recognized.
    """
    original = Exception(
        _MYSQL_DUPLICATE_ENTRY_CODE,
        "Duplicate entry",
    )
    error = IntegrityError("INSERT INTO records", {}, original)
    assert is_unique_constraint_violation(error)


def test_reject_non_unique_and_unrelated_errors() -> None:
    """Do not treat unrelated driver failures as unique conflicts.

    Returns:
        ``None`` after asserting both failure shapes are rejected.
    """
    duplicate_code_mismatch = IntegrityError(
        "INSERT INTO records",
        {},
        Exception(_MYSQL_SYNTAX_ERROR_CODE, "Syntax error"),
    )
    assert not is_unique_constraint_violation(duplicate_code_mismatch)
    assert not is_unique_constraint_violation(RuntimeError("failure"))
