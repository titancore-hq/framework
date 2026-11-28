"""Share backend error classification for Database persistence helpers.

The adapter keeps dialect-specific duplicate-key recognition in one place.
"""

import sqlite3

from sqlalchemy.exc import IntegrityError

_MYSQL_DUPLICATE_ENTRY_CODE = 1062


def is_unique_constraint_violation(error: BaseException) -> bool:
    """Recognize supported driver codes for duplicate-key violations.

    Args:
        error: Native transaction error with chained SQLAlchemy causes.

    Returns:
        Whether a chained integrity error identifies a unique constraint.
    """
    current: BaseException | None = error
    while current is not None:
        if isinstance(current, IntegrityError):
            original = current.orig
            if isinstance(original, sqlite3.IntegrityError):
                return original.sqlite_errorcode in {
                    sqlite3.SQLITE_CONSTRAINT_UNIQUE,
                    sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY,
                }
            if (
                getattr(original, "sqlstate", None) == "23505"
                or getattr(original, "pgcode", None) == "23505"
            ):
                return True
            arguments = getattr(original, "args", ())
            if (
                isinstance(arguments, tuple)
                and arguments
                and arguments[0] == _MYSQL_DUPLICATE_ENTRY_CODE
            ):
                return True
        current = current.__cause__
    return False


__all__ = ["is_unique_constraint_violation"]
