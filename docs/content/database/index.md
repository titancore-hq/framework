---
title: PostgreSQL database
---

Titanspan provides an async PostgreSQL integration with an fluent
fluent query facade. SQLAlchemy owns model mapping, query compilation,
identity tracking, and transactions. Psycopg 3 owns driver I/O, pgvector-python
provides vector types and codecs, and Alembic owns schema migrations.

PostgreSQL with the pgvector extension is the only supported database. The
Python dependencies are included in the standard Titanspan installation.
Install PostgreSQL and pgvector on the database server before using vector
columns.

## Define models

Models use SQLAlchemy's public mapping API. The framework supplies one shared
declarative base and exports pgvector's `VECTOR` type:

```python
from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from titanspan.database import Model, VECTOR


class Author(Model):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    articles: Mapped[list[Article]] = relationship(
        back_populates="author",
    )


class Article(Model):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    title: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(VECTOR(1536))
    author: Mapped[Author] = relationship(back_populates="articles")
```

## Query and write

Create a `Database` with a PostgreSQL URL. Plain `postgresql://` URLs are
normalized to SQLAlchemy's async Psycopg 3 dialect. A session is one unit of
work: it commits when the block succeeds and rolls back when an exception
escapes.

```python
from titanspan.database import Database

database = Database("postgresql://user:password@localhost/app")

async with database.session() as session:
    author = await session.create(Author, name="Ada")
    await session.create(
        Article,
        author_id=author.id,
        title="Vector search",
        embedding=[0.1] * 1536,
    )

    nearest = await (
        session.query(Article)
        .where("title", "ilike", "%vector%")
        .with_relations("author")
        .nearest_to("embedding", [0.1] * 1536, metric="cosine")
        .limit(10)
        .get()
    )
```

`where` accepts `(column, value)` or `(column, operator, value)`. Supported
operators are `=`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not_in`, `like`,
`ilike`, `is`, and `is_not`. Column names must match mapped columns; values are
bound by SQLAlchemy. `with_relations` accepts mapped relationship paths such
as `author` or `posts.author`. `nearest_to` supports `cosine`, `l2`, `l1`, and
`inner_product` distance metrics on pgvector `VECTOR` columns.

Sessions also provide `model`, `where`, `create`, `save`, `find`, `delete`, and
`flush`. Queries provide `get`, `first`, `count`, `exists`, `update`, and
`delete`. A query starts from an explicit session rather than hidden
process-global model state. `session.query(Model)` remains available when the
lower-level terminology is clearer.

## Compose with FastAPI and the application container

Pass `DatabaseServiceProvider` with the application's other providers. It
owns one application-scoped engine and yields one committing session per
request:

```python
from titanspan import Application
from titanspan.database import DatabaseServiceProvider, DatabaseSession
from titanspan.foundation.http import FromContainer, inject
from titanspan.foundation.http import Kernel

database_url = "postgresql+psycopg://localhost/app"
application = Application()
application.register(DatabaseServiceProvider(database_url))
kernel = Kernel(application)


@kernel.asgi.get("/articles")
@inject
async def list_articles(
    session: FromContainer[DatabaseSession],
) -> list[dict[str, int | str]]:
    articles = await session.query(Article).order_by("id").get()
    return [
        {"id": article.id, "title": article.title}
        for article in articles
    ]
```

The provider closes the engine when the application shuts down. Applications
that do not configure the provider do not open database connections.

## Run migrations

Use Alembic's async migration environment. Import application model modules
before creating the migration config, and set `target_metadata` in
`migrations/env.py` from `config.attributes["target_metadata"]`.

```python
from alembic import command

from titanspan.database import Database

database = Database(database_url)
config = database.migration_config(script_location="migrations")
command.revision(config, message="create articles", autogenerate=True)
command.upgrade(config, "head")
```

Alembic autogeneration produces candidate revisions. Review generated files
before applying them. A revision that first uses vector columns should enable
the PostgreSQL extension with `CREATE EXTENSION IF NOT EXISTS vector`. The
migration config contains the connection credentials; never log it.

For the implementation boundary, see [Architecture](../architecture/).

Register `DatabaseServiceProvider()` to read the required `database.url`
and optional `database.echo` from application configuration. Explicit
constructor URLs remain supported.
