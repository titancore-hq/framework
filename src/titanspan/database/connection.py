"""Validate and adapt PostgreSQL connection URLs.

SQLAlchemy and Psycopg own their respective connection pools.
"""

from sqlalchemy.engine import URL, make_url


def database_url(value: str | URL) -> URL:
    """Parse a SQLAlchemy URL with the supported driver.

    Args:
        value: SQLAlchemy PostgreSQL connection URL.

    Returns:
        Parsed SQLAlchemy URL.

    Raises:
        ValueError: If the URL does not select Psycopg.
    """
    url = make_url(value)
    if url.drivername != "postgresql+psycopg":
        message = "The database URL must use postgresql+psycopg."
        raise ValueError(message)
    return url


def postgres_dsn(value: str) -> str:
    """Convert a PostgreSQL URL to a native Psycopg connection string.

    Args:
        value: PostgreSQL URL with or without the SQLAlchemy Psycopg suffix.

    Returns:
        Native PostgreSQL URL for opening a connection.

    Raises:
        ValueError: If the URL selects unsupported infrastructure.
    """
    url = make_url(value)
    if url.drivername in {"postgresql", "postgres"}:
        return value
    return (
        database_url(value)
        .set(drivername="postgresql")
        .render_as_string(
            hide_password=False,
        )
    )
