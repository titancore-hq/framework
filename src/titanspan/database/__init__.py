"""Expose Titanspan's PostgreSQL model and fluent database integration.

SQLAlchemy, Psycopg 3, pgvector-python, and Alembic provide the underlying
database mechanisms.
"""

from pgvector.sqlalchemy import VECTOR

from titanspan.database.model import Model
from titanspan.database.providers import DatabaseProvider
from titanspan.database.query import Query
from titanspan.database.session import Database, DatabaseSession

__all__ = [
    "VECTOR",
    "Database",
    "DatabaseProvider",
    "DatabaseSession",
    "Model",
    "Query",
]
