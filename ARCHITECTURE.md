# Architecture

Titanspan is an opinionated, async-first Python application framework for
agentic AI, stateful workflows, orchestration, and concurrent data
processing. The framework supplies application conventions and composition
over established Python libraries.

## Design order

1. Delegate infrastructure mechanics to a mature dependency.
2. Adapt only where an application boundary needs Titanspan conventions.
3. Compose dependencies through the application lifecycle.
4. Extend only when a demonstrated use case remains.

The framework does not own a dependency-resolution engine, HTTP server,
router, or settings parser.

## Active foundation

| Area | Responsibility |
| --- | --- |
| `titanspan` | Public exports and framework version. |
| `titanspan.foundation` | Application root, filesystem paths, ASGI host, and lifecycle. |
| `titanspan.config` | Pydantic Settings base class. |
| `titanspan.dependencies` | Dishka and FastAPI integration exports. |

`Application` accepts Dishka providers and optional Pydantic Settings.
Dishka owns dependency graphs, scopes, and provider resources. FastAPI and
Starlette own routing, request and response handling, and ASGI protocol
behavior. FastAPI's lifespan starts and closes the container.

The application exposes `application.asgi` as the host integration boundary.
Application code may use FastAPI's public APIs and Dishka's supported
FastAPI integration without a Titanspan-specific routing or injection
engine.

## Dependency ownership

The framework declares only dependencies required by its retained runtime.
Development and testing dependencies remain in the development dependency
group. A future integration must verify its library API and locked version,
declare runtime dependencies accurately, and prove the integration through
the official application skeleton.

Preferred future engines include HTTPX for outgoing requests, SQLAlchemy and
Alembic for persistence, AnyIO for concurrency, Taskiq for background work,
LangGraph for stateful AI workflows, and Polars with Apache Arrow for data
processing. These are preferences, not installed or implemented capabilities.

## Application lifecycle

Application construction resolves a trusted base path, creates a Dishka
container from supplied providers, registers optional settings in the
application scope, and creates a FastAPI host. ASGI lifespan startup enters
the container. Shutdown closes it so Dishka can finalize owned resources.
The application can also be managed with an asynchronous context manager.

## Testing boundary

Unit tests verify the small package API and repository tooling. Integration
tests exercise real Dishka providers and FastAPI requests. The
[application skeleton](https://github.com/titanspan/titanspan) is the primary
consumer and must install against an exact verified framework revision.
