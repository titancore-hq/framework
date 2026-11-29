"""Expose the declarative model base.

SQLAlchemy owns mapped models and relationships.
"""

from titanspan.database.orm.model import Model

__all__ = ["Model"]
