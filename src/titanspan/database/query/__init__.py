"""Expose the fluent SQLAlchemy query builder.

Use the native statement for advanced selection and composition.
"""

from titanspan.database.query.builder import Query

__all__ = ["Query"]
