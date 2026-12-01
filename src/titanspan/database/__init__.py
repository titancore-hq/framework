"""Expose Titanspan's PostgreSQL model and fluent database integration.

SQLAlchemy, Psycopg 3, pgvector-python, and Alembic provide the underlying
database mechanisms.
"""

# pgvector-python exposes runtime SQLAlchemy types without Pyright stubs.
from pgvector.sqlalchemy import (  # pyright: ignore[reportMissingTypeStubs]
    VECTOR,
)

from titanspan.database.database import Database
from titanspan.database.model import Model
from titanspan.database.query import Query
from titanspan.database.service_provider import DatabaseServiceProvider
from titanspan.database.session import DatabaseSession

__all__ = [
    "VECTOR",
    "Database",
    "DatabaseServiceProvider",
    "DatabaseSession",
    "Model",
    "Query",
]
