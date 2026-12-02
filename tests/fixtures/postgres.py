"""Select PostgreSQL settings for infrastructure-backed tests.

CI may provide an explicit URL, while local development can use the standard
Unix-socket database without exporting an environment variable.
"""

from __future__ import annotations

import getpass
import os
from pathlib import Path
from tempfile import gettempdir
from typing import TYPE_CHECKING

import psycopg

if TYPE_CHECKING:
    from collections.abc import Iterable

DATABASE_URL_ENV = "TITANCORE_TEST_DATABASE_URL"
DATABASE_NAME = "titancore_test"
SOCKET_HOSTS = (
    str(Path(os.sep) / "tmp"),
    gettempdir(),
    str(Path(os.sep) / "var" / "run" / "postgresql"),
)


def resolve_postgres_url() -> str | None:
    """Return the explicit or detected local PostgreSQL URL.

    Returns:
        The configured URL, a detected local URL, or ``None`` when no
        usable local database is available.
    """
    configured = os.environ.get(DATABASE_URL_ENV)
    if configured:
        return configured

    return local_postgres_url()


def local_postgres_url(
    hosts: Iterable[str] = SOCKET_HOSTS,
) -> str | None:
    """Find the first reachable local test database socket.

    Args:
        hosts: Unix-socket directories to probe in order.

    Returns:
        A SQLAlchemy Psycopg URL, or ``None`` when no host responds.
    """
    username = getpass.getuser()
    for host in hosts:
        if _can_connect(host, username):
            return (
                f"postgresql+psycopg://{username}@/{DATABASE_NAME}?host={host}"
            )

    return None


def _can_connect(host: str, username: str) -> bool:
    """Check one local PostgreSQL socket without changing database state.

    Args:
        host: Unix-socket directory to probe.
        username: Local database role to use.

    Returns:
        Whether the test database accepts a short-lived connection.
    """
    try:
        connection = psycopg.connect(
            host=host,
            dbname=DATABASE_NAME,
            user=username,
            connect_timeout=1,
        )
    except psycopg.Error:
        return False

    connection.close()
    return True


__all__ = [
    "DATABASE_NAME",
    "DATABASE_URL_ENV",
    "SOCKET_HOSTS",
    "local_postgres_url",
    "resolve_postgres_url",
]
