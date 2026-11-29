---
title: Architecture
---

Titanspan is an async-first application framework for agentic AI, stateful
workflows, orchestration, and concurrent data processing. It provides
application conventions and composition over established Python libraries.

## Principles

1. **Delegate.** Use a mature library for infrastructure mechanics.
2. **Adapt.** Add a narrow adapter only when an application boundary needs it.
3. **Compose.** Keep services and lifecycles connected through the application.
4. **Extend only where needed.** Add framework behavior for a demonstrated
   application requirement.

The framework currently delegates dependency resolution to Dishka, typed
settings to Pydantic Settings, and ASGI hosting and routing to FastAPI and
Starlette. It does not implement its own dependency engine, routing system,
configuration parser, or HTTP client.

## Components

Foundation composes the application. Config owns typed settings. Container
provides Dishka integration. HTTP, Database, and Cache manage the HTTPX
client, the SQLAlchemy pool, request sessions, and the Redis cache client.

AI owns models, embeddings, and memory. Workflows owns checkpoint
integration. Tools owns retrieval and MCP. Queue manages the native
Taskiq broker. The `titanspan.facades` component exposes typed conveniences
over services that the container already manages.

Keep each provider in its component. Use public dependency APIs for
execution and expose the native objects to the application. Create a
component when it has an implemented responsibility.

## Application composition

An application creates a `titanspan.Application`, passes Dishka providers
and optional settings, then uses `application.asgi` as its FastAPI app.
FastAPI's lifespan starts and shuts down the Dishka container. Tests cover
base-directory resolution, provider resolution, request injection, and
resource cleanup.

The official
[application skeleton](https://github.com/titanspan/titanspan) is the primary
consumer and practical example of these APIs. Framework work should begin
with an application requirement demonstrated there.

## Scope

Application code defines graphs, tasks, and authorization. The framework
provides native AI integration and keeps new work tied to demonstrated
skeleton needs. Comprehensive feature parity is outside this scope.
