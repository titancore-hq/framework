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
from titanspan.dependencies import Provider, Scope, provide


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
from titanspan.dependencies import FromDishka, inject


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

## Register native clients

Register `HttpClientProvider()` and `DataProvider(database_url, cache_url)`
with `Application`. Load the URLs from validated application settings.
Use a `postgresql+asyncpg` URL for PostgreSQL and a `redis` or `rediss`
URL for the cache.

Request `httpx.AsyncClient`, `sqlalchemy.ext.asyncio.AsyncEngine`, or
`redis.asyncio.Redis` from Dishka to use a shared client or pool.
In a route, inject `sqlalchemy.ext.asyncio.AsyncSession` to get a session
for that request. The application controls database transactions.

## Compose AI services

Run `uv sync --locked --extra ai` in the framework checkout. In an
application, declare the `titanspan[ai]` dependency.

Use `ChatOpenAI` and `OpenAIEmbeddings` from `langchain_openai`. Read
model identifiers and credentials from application settings. Use the native
`ainvoke`, `astream`, `bind_tools`, and `with_structured_output` methods
on a model that supports those operations. Use `FakeListChatModel` from
`langchain_core.language_models.fake_chat_models` for deterministic tests.

Use `StateGraph` from LangGraph to define and compile each workflow. Open
`AsyncPostgresStore` for memory and `AsyncRedisSaver` for checkpoints.
Register these context-managed resources as application-scoped Dishka
providers when the application uses them. Run the store's `setup()` and
the checkpointer's `asetup()` during infrastructure setup.

Use a dedicated Redis instance for checkpoints. Enable persistence and
set the eviction policy to `noeviction`. Use a Redis release with the
JSON and search commands required by the checkpointer.

Build checkpoint thread identifiers and memory namespaces from the
authenticated user identifier on the server. Keep the user identifier
in every read and write, including workflow resumption. To resume an
interrupted workflow, call its compiled graph with `Command(resume=value)`
and the same scoped thread identifier.

Use the native LangChain PostgreSQL integration for semantic retrieval.
Enable the PostgreSQL `vector` extension through an application migration.
Use LangChain MCP adapters with trusted server configurations. Taskiq can
run application workflows from the same bootstrap in a worker process.
Pass user and thread identifiers as job arguments. Create each service in
the worker process through the application container.

### Test checkpoint resumption

Set `CHECKPOINT_REDIS_URL` to a dedicated Redis instance. Run this example
with the `ai` extra installed. It uses a local model with a fixed response.

```python
import asyncio
from os import environ
from typing import TypedDict

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class ReviewState(TypedDict, total=False):
    question: str
    answer: str


async def review(state: ReviewState) -> ReviewState:
    decision = interrupt(state["question"])
    model = FakeListChatModel(responses=[str(decision)])
    response = await model.ainvoke(state["question"])
    return {"answer": response.text}


async def main() -> None:
    builder = StateGraph(ReviewState)
    builder.add_node("review", review)
    builder.add_edge(START, "review")
    builder.add_edge("review", END)

    async with AsyncRedisSaver.from_conn_string(
        environ["CHECKPOINT_REDIS_URL"],
    ) as saver:
        await saver.asetup()
        workflow = builder.compile(checkpointer=saver)
        # In an API, obtain the user UUID from the authenticated session.
        config = {"configurable": {"thread_id": "demo-user:review-1"}}
        await workflow.ainvoke({"question": "Approve this request?"}, config)
        result = await workflow.ainvoke(Command(resume="Approved"), config)
        print(result["answer"])


asyncio.run(main())
```

The lockfile keeps Taskiq on 0.12. Taskiq Redis 1.2.2 imports
compatibility helpers that Taskiq 0.13 removed.
