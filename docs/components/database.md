---
title: Database
---

Set `DATABASE__URL` to a `postgresql+psycopg` URL before calling
`bootstrap()`. For explicit composition, register `DatabaseProvider`
from `titanspan.database` with the validated URL.

Inject `AsyncEngine` for the shared engine or `AsyncSession` for the
current request session. The application controls the transaction.

## Models and fluent queries

Derive a model from `titanspan.database.orm.Model`. Use SQLAlchemy types
and mapping conventions.

```python
from sqlalchemy.orm import Mapped, mapped_column

from titanspan.database.orm import Model
from titanspan.facades import DB


class User(Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    active: Mapped[bool] = mapped_column(default=True)
```

Model and DB facade operations resolve the configured native session
from the active request or execution scope. Inject
`FromDishka[AsyncSession]` for direct native access. In a worker or workflow, resolve the native
`async_sessionmaker[AsyncSession]` from the application container. Enter
`async with DB.scope(factory)` in each task that uses the database.

```python
async with DB.transaction():
    user = await User.create(name="Ada")
    user.name = "Ada Lovelace"
    await user.save()

users = await (
    User.where(User.active, True)
    .where_in("name", ["Ada Lovelace", "Grace Hopper"])
    .order_by("name")
    .limit(10)
    .get()
)
```

Use `find`, `all`, `create`, `save`, and `delete` on mapped models.
The query supports `where`, `where_in`, `where_null`, `order_by`, `limit`,
`offset`, `get`, `first`, `find`, `count`, `exists`, `update`, `delete`,
and `with_`. Use `where("id", 10, ">=")` for comparisons. The other
operators are `=`, `!=`, `<`, `<=`, and `>`. Names must match mapped
columns or relationships. `with_("posts")` uses native select-in loading.
Bulk writes apply to the selected rows, including ordering and limits.

Use `query.statement` for the native `Select`. Use `await DB.session()`
for SQLAlchemy Core or advanced ORM operations.

## Transactions

Start `DB.transaction()` before reads or writes that belong to the same
transaction. Model writes flush and return generated values. Bulk writes
execute in the current transaction. On success, the outer transaction
commits. On error, it rolls back.

If an earlier query started a transaction automatically, the first
explicit `DB.transaction()` block takes ownership of it. The block commits
on success or rolls back on error. Inside an explicitly managed transaction,
`DB.transaction()` opens a savepoint. Closing a session scope rolls back
pending work. Give each concurrent task its own session scope.

## Migrations and vector storage

Use an application-owned Alembic environment and native revision files.
In a console or setup process, use `Migrator(Config("alembic.ini"), url)`
from `titanspan.database.migrations`. Call `revision(message)`,
`upgrade()`, `current()`, or `downgrade()`. Native commands such as
`alembic revision -m "create users"`, `alembic upgrade head`,
`alembic current`, and `alembic downgrade -1` also work with the configured
Alembic environment.

Enable `CREATE EXTENSION IF NOT EXISTS vector` in a migration. Declare
a mapped column with `Vector(dimensions)` from `titanspan.database.vector`.
Use `Document.query().where("user_id", user_id).nearest("embedding", vector)`
and add `.limit(5)` to get the five nearest rows. The query orders by
ascending Euclidean distance. Generate the vector with the configured
AI model before passing it to the database.
