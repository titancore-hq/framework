# Architecture

Titancore is an opinionated, async-first Python application framework for
agentic AI, stateful workflows, orchestration, and concurrent data
processing. The framework supplies application conventions and composition
over established Python libraries.

## Design order

1. Delegate infrastructure mechanics to a mature dependency.
2. Adapt only where an application boundary needs Titancore conventions.
3. Compose dependencies through the application lifecycle.
4. Extend only when a demonstrated use case remains.

The framework does not own a dependency-resolution engine or HTTP server.
Native Python evaluates trusted mappings and PyYAML parses literal files; Titancore provides the small repository,
bootstrap, and route-declaration boundaries around those dependencies.

## Active foundation

| Area                      | Responsibility                                                                     |
| ------------------------- | ---------------------------------------------------------------------------------- |
| `titancore`               | Public exports and framework version.                                              |
| `titancore.foundation`    | Application root, filesystem paths, HTTP kernel, and lifecycle.                    |
| `titancore.config`        | Application-owned dotted configuration repository.                                 |
| `titancore.http`          | Request, upload, and response adapters over the HTTP host.                         |
| `titancore.auth`          | JWT bearer authentication and application account lookup.                          |
| `titancore.authorization` | Application abilities, model policies, and authorization middleware.               |
| `titancore.hashing`       | Password hashing over argon2-cffi and bcrypt.                                      |
| `titancore.filesystem`    | Local and S3-compatible disks over fsspec and s3fs.                                |
| `titancore.validation`    | Pydantic schema outcomes, factory, facade, and API field errors.                   |
| `titancore.pipeline`      | Immutable sequential stages with container resolution.                             |
| `titancore.concurrency`   | Native asyncio TaskGroup and blocking I/O threads.                                 |
| `titancore.parallel`      | Application-owned native thread and process pools.                                 |
| `titancore.cache`         | Redis-backed application cache and lifecycle provider.                             |
| `titancore.logging`       | framework-shaped channels, facade, and exception reporting.                        |
| `titancore.routing`       | framework-shaped route declarations and FastAPI compilation.                       |
| `titancore.container`     | framework-shaped container and service declarations.                               |
| `titancore.database`      | PostgreSQL models, async sessions, fluent queries, migrations, and vector support. |

`Application` exposes framework-shaped registration and array access while
delegating providers, graphs, scopes, and resources to the configured
resolver. Bootstrappers
register environment and configuration repositories through that public API.
FastAPI and Starlette own route matching, request and response handling, and
ASGI protocol behavior. Titancore's routing adapter discovers `routes/api.py`,
collects framework-shaped declarations, and compiles them into FastAPI. The
foundation HTTP kernel pairs FastAPI's lifespan with the application container.

The application skeleton instantiates the kernel and exposes its `asgi`
property as the host integration boundary. Application code may use the
`Route` facade in `routes/api.py` for grouped API declarations while FastAPI
continues to own the final ASGI integration.

The default bootstrap sequence creates the configured logging manager and
exception handler. The HTTP kernel registers the handler with FastAPI; a
separate Console kernel reuses its reporting and console rendering methods.

`titancore.cache` delegates connection and atomic counter mechanics to Redis
and redis-py while owning the namespace and serialization boundary.

`titancore.database` delegates object mapping, SQL compilation, driver I/O,
vector codecs, and migrations to SQLAlchemy, Psycopg 3, pgvector-python, and
Alembic. Its `Database` owns the engine and migration boundary while
`DatabaseSession` owns model writes and query entry points. `DatabaseServiceProvider`
supplies an application-scoped engine and request-scoped session through the
application container. The fluent query facade accepts mapped field names and
bound values; it does not expose SQLAlchemy's query builder as the
application-facing API. PostgreSQL with the pgvector extension is the only
supported database, and Redis is the only supported cache backend.

## Dependency ownership

The framework declares dependencies required by its retained runtime.
Development and testing dependencies remain in the development dependency
group. A future integration must verify its library API and locked version,
declare runtime dependencies accurately, and prove the integration through
the official application skeleton.

`titancore.ai` composes LangChain model adapters and LangGraph execution with
application-owned cache, container, logging, concurrency, and parallel services.
OpenAI and Anthropic SDKs own provider protocols. Redis checkpoints require
RedisJSON and RediSearch on database zero. Checkpoint namespaces stay separate
from ordinary cache flushes. Application prompts, policies, and business
records remain application concerns.

Dedicated data-processing APIs and additional RAG/MCP integrations
remain planned. The framework supplies no replacement engines for them.

## Application lifecycle

Application construction resolves a trusted base path and creates an empty
application container. The application skeleton registers providers and
instantiates the HTTP kernel. The kernel supplies the bootstrap sequence,
which loads dotenv and YAML mappings. ASGI lifespan startup enters the
container. Shutdown closes it so the resolver can finalize owned resources.
The application can also be managed with an asynchronous context manager
after an explicit `bootstrap_with` call.

## Testing boundary

Unit tests verify the public package API and query translation. Integration
tests exercise PostgreSQL, pgvector migrations, real providers, and FastAPI
requests. The
[application skeleton](https://github.com/titancore-hq/titancore) is the primary
consumer and must install against an exact verified framework revision.

## Reference application extraction

The Console kernel delegates parsing to argparse and async entry to asyncio.
It shares the application lifecycle and exception handler. Migration commands
use the database-owned Alembic configuration. Schema/Blueprint only declare
native SQLAlchemy columns and invoke Alembic operations; they do not compile
SQL or maintain another revision ledger.

Factories compose application defaults with ORM model constructors and session
writes. Seeders compose registered data declarations through the same
container. Auth owns generic model lookup and gate provisioning. Product
models, eligibility rules, prompts, demo data and source policies remain in
applications. Native SDK embeddings and generic rank fusion belong to AI.

## Durable jobs and events

Events adapt Blinker signals through application-local namespaces. Queue
providers register application jobs in the canonical container and delegate
transport to Taskiq Redis Streams. Workers construct their own application
resources. Native receivers bound concurrency and prefetch, and unsafe
result metadata is removed before JSON persistence. Database post-commit
callbacks publish after successful commit; they are not an atomic outbox.

Alembic remains authoritative for applied revisions. Invocation batch metadata
is recorded in the same PostgreSQL transaction through its public version
callback. Last-batch rollback currently requires a linear revision history;
explicit native revision rollback remains available.
