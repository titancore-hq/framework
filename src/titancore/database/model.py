"""Define the SQLAlchemy declarative base used by Titancore models.

SQLAlchemy owns object mapping and schema metadata.
"""

from sqlalchemy.orm import DeclarativeBase


class Model(DeclarativeBase):
    """Base class for application-owned PostgreSQL models.

    Applications declare mapped columns and relationships with SQLAlchemy's
    public ORM mapping API.
    """


__all__ = ["Model"]
