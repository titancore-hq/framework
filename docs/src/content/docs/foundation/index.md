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

Use Dishka's provider API through the Titanspan dependency module:

```python
from titanspan import Application
from titanspan.container import Provider, Scope, provide


class GreetingService:
    def message(self) -> str:
        return "Hello"


class AppProvider(Provider):
    @provide(scope=Scope.APP)
    def greeting(self) -> GreetingService:
        return GreetingService()


application = Application(providers=(AppProvider(),))
```

The `providers` argument accepts Dishka providers. Titanspan adds Dishka's
FastAPI integration and pairs the container lifecycle with ASGI startup and
shutdown. Request injection uses Dishka's supported FastAPI integration:

```python
from titanspan.container import FromDishka, inject


@application.asgi.get("/welcome")
@inject
async def welcome(service: FromDishka[GreetingService]) -> dict[str, str]:
    return {"message": service.message()}
```

Routes, request parsing, response handling, and ASGI protocol behavior belong
to FastAPI and Starlette. Titanspan does not provide a parallel routing or
HTTP stack.

## Lifecycle

FastAPI's lifespan starts and closes the application container. An
application can also be managed directly with `async with application`.
Access `application.services` only after startup. Dishka finalizes resources
declared by providers when the application shuts down.

The current foundation does not include application discovery, implicit
global state, a custom service registry, or component auto-registration.

## HTTP, Database, and Cache

Register `HttpClientProvider()` from `titanspan.http.client`,
`DatabaseProvider(database_url)` from `titanspan.database`, and
`CacheProvider(cache_url)` from `titanspan.cache` as needed. Load the
connection URLs from application settings. Use `postgresql+asyncpg` for
the SQLAlchemy pool and `redis` or `rediss` for the cache.

Inject the native `AsyncClient`, `AsyncEngine`, or `Redis` to use a
shared service. Inject `AsyncSession` in a route to receive one session
for that request. The application controls the transaction.

Import `Http` from `titanspan.facades` to inject the HTTP facade.
Call `await http.get(url)` on the injected instance. Use `http.client`
for the full HTTPX API.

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

Register `MemoryProvider` from `titanspan.ai.memory` with a validated
PostgreSQL URL. Use the native `AsyncPostgresStore` for memory. Run its
`setup()` as part of application database setup before serving requests.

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
