"""Expose native SQLAlchemy vector columns.

Declare a fixed dimension on model columns when possible.
"""

from titanspan.database.vector.store import Vector

__all__ = ["Vector"]
