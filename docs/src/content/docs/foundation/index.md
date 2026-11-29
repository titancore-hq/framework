---
title: Application foundation
---

The retained framework foundation composes application paths, settings,
Dishka providers, and a FastAPI host. The application owns the container
lifecycle. Dishka owns dependency resolution and resource finalization.

## Create an application

```python
from titanspan import Application

application = Application(base_path=".")
app = application.asgi
```

`base_path` is expanded and resolved at construction. When omitted, the
current working directory is used. `application.path("storage", "logs")`
joins trusted path segments beneath that base; it does not validate external
input.

## Register services

Use `Container()` for standalone services. Use `Application()` for the
same container API with FastAPI.

```python
from titanspan.container import Container


class GreetingService:
    def message(self) -> str:
        return "Hello"


container = Container().singleton(GreetingService)
async with container:
    greeting = await container.make(GreetingService)
```

Use `bind(key, implementation)` for an uncached service.
Use `singleton(key)` for a service shared within the application.
Use `scoped(key)` to share a service within one request or execution.
Each method also accepts a typed factory. Give a factory a return type
when you pass the factory without a separate key.

Use `instance(key, value)` to register an existing value.
Use `alias(source, target)` to resolve the source under another type.
Complete registration before startup. Use `container.native` for the
started Dishka container.

## Application providers

Pass framework provider classes and native Dishka provider instances
in `Application(providers=(...))`. The application calls `register()`,
validates the native graph, and calls `boot()`. Boot can resolve services.
Dishka closes any resources initialized before a startup failure.

```python
from titanspan.facades import App
from titanspan.foundation import Application, ServiceProvider


class GreetingProvider(ServiceProvider):
    def register(self) -> None:
        self.app.scoped(GreetingService)


application = Application(providers=(GreetingProvider,))
async with application, application.scope():
    greeting = await App.make(GreetingService)
```

Use `async with application.scope() as scope` in each background task
or workflow execution. Use `scope.make(Service)` or `App.make(Service)`
within that scope. Application scope is active inside
`async with application`. A request or execution scope belongs to the
task that entered it. Open a separate scope in each concurrent task.

## Inject services in HTTP handlers

```python
from titanspan.container import Inject, inject


@application.asgi.get("/welcome")
@inject
async def welcome(service: Inject[GreetingService]) -> dict[str, str]:
    return {"message": service.message()}
```

## Lifecycle

FastAPI lifespan starts and closes the application. Each HTTP request
opens a native Dishka request scope. `Inject` and `App.make()` use the
same scope. A background execution scope has no HTTP request context.
Use `application.services` or `application.native` for the native
application container.

## Standard application bootstrap

Call `titanspan.foundation.bootstrap()` to configure HTTPX, cache,
structured logging, events, and password hashing. Set `DATABASE__URL`
to enable PostgreSQL or `CACHE__URL` to enable Redis. Set `STORAGE_ROOT`
to enable the local disk. Use `APP__NAME` to set the application name.
The bootstrap loads `ApplicationSettings` from the environment once.
Pass additional providers to compose application and AI services.

Use `Config.get("app.name")` within an active application or execution.
Missing keys return the supplied default. Use `await Cache.store("memory")`
for the bounded process-local store. Workers have independent memory
stores. `Cache.clear()` clears only framework cache keys. Redis values
use JSON serialization.

Use `await Storage.disk()` for the configured local disk. It accepts
relative paths and rejects absolute paths, traversal, and symlink
escapes. Keep the disk directory under application control.

Use `Event.listen(EventType, async_listener)` from the application
context. Dispatch with `await Event.dispatch(event)`. Blinker does not
guarantee listener order. Listener errors propagate. Use `Log.info()`
and other logging levels to add structured fields. Set `JSON_LOGS=true`
to render JSON through standard logging. Each execution has its own
`execution_id` field.

Use `collect(items)` for eager typed transformations and
`await Concurrent.run(operation_one, operation_two)` for independent
async operations. The result follows argument order. AnyIO cancels
sibling operations when one fails.

## API authentication

Pass `AuthProvider(settings, account_lookup, subject_lookup)` to the
standard bootstrap. Supply `AuthSettings` with an issuer, audience, and
a randomly generated signing key. Store password hashes with
`await Hash.make(password)`. The account lookup returns a `LoginRecord`
with its stored hash and trusted `Principal`. The subject lookup returns
the current principal or None for an inactive account.

Use `await Auth.attempt(credentials)` in a login endpoint. It returns an
expiring bearer token or None. Install FastAPI's
`Depends(require_user)` on protected endpoints, then use
`await Auth.user()` to read the verified principal in the request.
The application authorizes access to each resource. A token remains
usable until expiration while its subject remains active. Revocation
of individual tokens is outside this API.

## HTTP, Database, and Cache

Register `HttpClientProvider()` from `titanspan.http.client`,
`DatabaseProvider(database_url)` from `titanspan.database`, and
`CacheProvider(cache_url)` from `titanspan.cache` as needed. Load the
connection URLs from application settings. Use `postgresql+psycopg` for
the SQLAlchemy pool and `redis` or `rediss` for the cache.

Inject the native `AsyncClient`, `AsyncEngine`, or `Redis` to use a
shared service. Inject `AsyncSession` in a route to receive one session
for that request. The application controls the transaction.

Import `Http` from `titanspan.facades` to inject the HTTP facade.
Call `await http.get(url)` on the injected instance. Use `http.client`
for the full HTTPX API.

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

## AI and memory

Install with `uv sync --locked --extra ai` in the framework checkout.
In an application, declare the `titanspan[ai]` dependency.

Register `ModelProvider` from `titanspan.ai` with two model factories.
Use settings to select native models and identifiers.

```python
from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings

from titanspan.ai import ModelProvider

models = ModelProvider(
    chat=lambda: init_chat_model("openai:gpt-4o-mini"),
    embeddings=lambda: init_embeddings("openai:text-embedding-3-small"),
)
```

Inject `BaseChatModel` or `Embeddings`. Use the model's native methods for
async invocation, streaming, tool calls, and structured output. Use the
LangChain fake models and deterministic embeddings for local tests.

Register `MemoryProvider` from `titanspan.ai.memory` with the same
PostgreSQL URL used for the database. A native `postgresql` URL also
works. LangGraph opens its own Psycopg pool. Run `AsyncPostgresStore.setup()`
as part of database setup before serving requests.

For semantic search, pass a native index such as
`index={"dims": 1536, "embed": embedding_model, "fields": ["text"]}`.
Match the dimension to the configured embedding model. Search requires
an index. Key operations also work without an index.

Inject `Memory` from `titanspan.facades` with `FromDishka[Memory]`.
Select a namespace with an identity obtained from a trusted context.

```python
preferences = memory.namespace("users", str(authenticated_user.id))
await preferences.put("language", {"text": "Python"})
value = await preferences.get("language")
matches = await preferences.search("Preferred programming language")
await preferences.delete("language")
```

Use an application-owned category and identifier for user, agent, or
workflow memory. Derive the user identifier from authentication before
selecting the namespace. Keep client-supplied namespace values out of
authorization decisions. Use `memory.store` for native LangGraph access.

PostgreSQL persists memory. The application Redis cache stores temporary
results. Dedicated checkpoint Redis stores workflow state for resumption.

## Workflows and checkpoints

Register `CheckpointProvider` from `titanspan.workflows` with a dedicated
Redis URL. It uses the cache provider to compare Redis server identities
at first resolution. Both connections must permit `INFO server`. Different
logical databases on one server fail this check.

Use a standalone checkpoint Redis instance with JSON and search support,
an append-only file on persistent storage, and the `noeviction` policy.
The provider checks server identity. The operator configures persistence
and eviction. The smoke test verifies a graceful container restart. It
does not measure data loss after an abrupt host failure.

Resolve `AsyncRedisSaver` and run its `asetup()` during infrastructure
setup. Pass the native saver and store to `StateGraph.compile()`. Use
the compiled graph for async invocation, streaming, and state transitions.
Resume an interrupt with `Command(resume=value)` and the same thread ID.

Build thread IDs and memory namespaces on the server from the authenticated
user ID. The application must enforce this boundary for every read and
write. Use a user filter when querying documents from a shared table.

## Tools and Queue

Register `RetrievalProvider` from `titanspan.tools` with the name of a
table installed by the application. Install the PostgreSQL vector extension
and prepare the table through migrations. Inject `PGVectorStore` to add
documents and search them with the configured embeddings. Use native
document loaders and text splitters.

Register `MCPProvider` with trusted server connection settings. Inject
`MultiServerMCPClient` to discover and invoke native tools. Keep server
commands and URLs in application configuration.

Register `QueueProvider` from `titanspan.queue` with the native Redis
broker that declares your tasks. Use a queue server separate from cache
clearing and eviction. Use Taskiq to start a worker. Open the application
container in the worker and pass serializable inputs to tasks. The
locked Taskiq 0.12 release works with Taskiq Redis 1.2.2.

Run `make ai-smoke` for a local example. It exercises checkpoint resumption,
cache isolation, semantic retrieval, a local MCP tool, and a Taskiq worker
without a paid model API.
