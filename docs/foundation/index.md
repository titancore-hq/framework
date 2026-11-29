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

See [service registration](../components/container.md#register-services).

## Application providers

See [providers](../components/container.md#application-providers).

## Inject services in HTTP handlers

See [HTTP injection](../components/container.md#inject-services-in-http-handlers).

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
Missing keys return the supplied default. See the [cache guide](../components/cache.md)
for Redis settings and local storage for cached results.

For other services, see [filesystem](../components/filesystem.md),
[events](../components/events.md), and [logging](../components/logging.md).

For in-process work, see [collections](../components/collections.md),
[concurrency](../components/concurrency.md), and [support](../components/support.md).

## API authentication

See [API authentication](../components/authentication.md).

## HTTP, Database, and Cache

See [HTTP](../components/http.md), [database](../components/database.md),
and [cache](../components/cache.md) for provider setup and native access.

## Models and fluent queries

See [models and fluent queries](../components/database.md#models-and-fluent-queries).

## Transactions

See [transactions](../components/database.md#transactions).

## Migrations and vector storage

See [migrations and vector storage](../components/database.md#migrations-and-vector-storage).

## AI and memory

See [AI models](../ai/overview.md) and [memory](../ai/memory.md).

## Workflows and checkpoints

See [workflows and checkpoints](../ai/workflows.md).

## Tools and Queue

See [tools](../ai/tools.md) and [queue](../components/queue.md).
