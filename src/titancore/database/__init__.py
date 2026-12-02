"""Expose Titancore's PostgreSQL model and fluent database integration.

SQLAlchemy, Psycopg 3, pgvector-python, and Alembic provide the underlying
database mechanisms.
"""

# pgvector-python exposes runtime SQLAlchemy types without Pyright stubs.
from pgvector.sqlalchemy import (  # pyright: ignore[reportMissingTypeStubs]
    VECTOR,
)

from titancore.database.database import Database
from titancore.database.model import Model
from titancore.database.query import Query
from titancore.database.service_provider import DatabaseServiceProvider
from titancore.database.session import DatabaseSession

__all__ = [
    "VECTOR",
    "Database",
    "DatabaseServiceProvider",
    "DatabaseSession",
    "Model",
    "Query",
]
