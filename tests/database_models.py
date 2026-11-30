"""Provide shared SQLAlchemy models for database API tests.

The models exercise PostgreSQL columns and relationships without starting a
database connection during module import.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from titanspan.database import VECTOR, Model


class Author(Model):
    """Represent an author related to one or more articles.

    The relationship supports eager-loading tests for the fluent query API.
    """

    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    articles: Mapped[list[Article]] = relationship(
        back_populates="author",
    )


class Article(Model):
    """Represent an article with a PostgreSQL vector embedding.

    The shared table mapping is used by isolated and live database tests.
    """

    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    title: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(VECTOR(3))
    author: Mapped[Author] = relationship(back_populates="articles")
