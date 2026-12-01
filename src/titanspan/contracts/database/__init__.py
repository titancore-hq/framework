"""Expose database contracts without importing concrete infrastructure.

Concrete SQLAlchemy adapters remain in the database package.
"""

from titanspan.contracts.database.database import Database
from titanspan.contracts.database.session import DatabaseSession

__all__ = ["Database", "DatabaseSession"]
