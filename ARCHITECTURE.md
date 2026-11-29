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

## Component ownership

| Component | Owns |
| --- | --- |
| Foundation | Application paths, composition, and lifecycle. |
| Config | Typed application settings. |
| Container | Fluent registrations, native Dishka scopes, and FastAPI injection. |
| HTTP | Application-scoped HTTPX client integration. |
| Database | PostgreSQL pool, scoped sessions, declarative models, queries, and migrations. |
| Cache | Native Redis access and bounded Cashews stores. |
| Auth | Request-local identity and native bearer validation. |
| Hashing | Argon2 password operations through pwdlib. |
| Events | Application-scoped Blinker signals. |
| Filesystem | A local fsspec disk with scoped paths. |
| Logging | Structlog events and execution context. |
| AI | Native LangChain models, embeddings, and LangGraph PostgreSQL memory. |
| Workflows | Native Redis checkpoints for application-defined LangGraph graphs. |
| Tools | Native retrieval and trusted MCP server connections. |
| Queue | Lifecycle of an application-configured Taskiq Redis broker. |
| Facades | Typed conveniences over configured services. |

Use a component package for each responsibility. Export public names
from its initializer. Put a provider in the component that owns the
integration. Keep the package root for public exports. The canonical
facade namespace is `titanspan.facades`. Facades use the application
container and own no infrastructure or global service instances.

## Dependency ownership

FastAPI and Starlette own HTTP serving and route selection. HTTPX owns
outgoing HTTP. Dishka owns dependency resolution and scopes. Pydantic owns
settings validation. PostgreSQL and SQLAlchemy own persistence, with
Alembic for migrations and pgvector for semantic search. Redis owns cache
and checkpoint storage. Taskiq owns queue execution. The optional AI
profile also supplies Typer and Rich for application console commands.
AnyIO provides asynchronous concurrency.

SQLAlchemy and LangGraph memory both use Psycopg 3. Each library owns
its native pool. SQLAlchemy owns application data and vector queries.
LangGraph uses a separate native pool for persistent memory. Redis cache
stores temporary data. A dedicated persistent Redis instance stores
workflow checkpoints.

AI applications define their models, graphs, tools, and tasks. LangChain
and LangGraph own inference and workflow execution. The official skeleton
drives new integration work. Add the minimum framework support for each
verified use case. Comprehensive feature parity is outside this scope.

The standard bootstrap loads validated settings and selects the configured
providers. Dishka owns application and execution lifetimes.

## Application lifecycle

Application construction resolves a trusted base path and creates the
FastAPI host. Startup runs provider registration hooks, builds and
validates one native Dishka graph, and runs provider boot hooks. Dishka
closes the graph and finalizes resources during shutdown or startup
failure.

Application, request, and explicit execution scopes bind the existing
native resolver for the `App` facade. A context variable restores the
previous binding when a scope exits. The framework does not store
dependencies or implement resolution separately from Dishka.

## Testing boundary

Unit tests verify the small package API and repository tooling. Integration
tests exercise real Dishka providers and FastAPI requests. The
[application skeleton](https://github.com/titanspan/titanspan) is the primary
consumer and must install against an exact verified framework revision.
