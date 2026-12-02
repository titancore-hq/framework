"""Expose database contracts without importing concrete infrastructure.

Concrete SQLAlchemy adapters remain in the database package.
"""

from titancore.contracts.database.database import Database
from titancore.contracts.database.session import DatabaseSession

__all__ = ["Database", "DatabaseSession"]
