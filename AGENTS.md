# Titancore Agent Instructions

This file is the canonical guidance for optional AI assistance in this
repository. Read it before making changes. Keep work focused on the user's
request and the current implementation.

## Project

Titancore is an opinionated, async-first Python application framework for
agentic AI, stateful workflows, orchestration, and concurrent data
processing. It aims to provide consistent conventions and application
composition over established Python libraries.

The runtime exposes `Application`, framework-shaped facades, an
application-owned configuration repository, a configured dependency resolver,
and an async PostgreSQL database integration using SQLAlchemy, Psycopg 3,
pgvector, and Alembic. `Application` resolves its root, loads environment and
YAML configuration, and manages the container lifecycle. The application
skeleton instantiates the separate HTTP kernel. Database resources integrate
through an explicit application provider. AI agents and durable workflows delegate to LangChain and LangGraph, with
Redis checkpoints and existing concurrency services. Durable queues delegate to Taskiq Redis Streams; application events use
Blinker. Dedicated data-processing modules remain future work.

Project slogan: **Engineer beyond limits.**

## Architecture

Use this order when a requested capability is added:

1. Delegate to an established dependency.
2. Add a small adapter when the framework needs a stable boundary.
3. Compose dependencies through the application lifecycle.
4. Extend only when a demonstrated requirement remains.

Do not recreate dependency injection, HTTP, ORM, workflow, concurrency, or
data-processing engines. Use public dependency APIs. Keep runtime modules
small, typed, and independently understandable. Do not add placeholders,
compatibility shims, speculative APIs, or dependencies for future work.

`Application` exposes framework-shaped registration methods over the delegated
resolver. It does not own a second service registry or a dependency-resolution
engine. Path helpers accept trusted application paths and do not validate
untrusted input.

Database support is limited to PostgreSQL with the Psycopg 3 driver and the
pgvector extension. SQLAlchemy and Alembic own ORM and migration mechanics;
Titancore supplies a small fluent query adapter and application lifecycle
provider.

Cache support is limited to Redis through redis-py. The cache repository owns
namespacing and value serialization, while Redis owns transport and atomic
operations. Do not add memory, filesystem, or alternate cache backends.

Hashing delegates password operations to argon2-cffi and bcrypt. New hashes
default to Argon2id. Filesystem disks support local storage and S3-compatible
object storage, including R2, through fsspec and s3fs. Keep transport and
cryptography inside those dependencies.

Authentication uses JWT bearer tokens through PyJWT. Applications implement
the account retrieval contract and register their provider explicitly.
Authorization gates delegate decisions to application abilities and policies.
Keep request identity scoped through context variables. HTTP middleware owns
bearer header parsing and JSON responses.

The HTTP module adapts Starlette requests, uploads, and response classes.
Alias wrapped upstream HTTP classes as BaseRequest, BaseResponse, and the
corresponding Base-prefixed class name. The kernel registers the HTTP
request provider automatically. Keep body parsing and response transport
with FastAPI and Starlette.

Validation delegates to Pydantic object models and constraints. Keep the
factory stateless, protocols in contracts, and field errors in the validation
module. The HTTP kernel owns 422 responses. Do not add a rule parser or
validation engine.

Pipelines execute sequential stages and resolve class stages through the
existing container. Concurrency delegates to asyncio TaskGroup and native
threads; parallel execution delegates to native thread or spawned process
pools. Process workers own their resources. Do not add a scheduler or a
second resource registry.

## framework-shaped boundaries

- Keep the public API framework-shaped and small. `Application` accepts only
  `base_path`; the application skeleton instantiates the separate HTTP
  kernel, and bootstrap sequences are supplied externally.
- `titancore.container` is the only public container and service-declaration
  boundary. Use its `bind`, `singleton`, `instance`, `rebind`, `bound`,
  `make`, `call`, and array-access APIs. Do not add a second registry.
- Keep native resolver classes and HTTP integration objects private to their
  owning container or HTTP integration module. Do not expose native names or
  recreate a public `dependencies.py` adapter module.
- Use domain-specific contract aliases when aliases are needed, such as
  HashManagerContract and DatabaseSessionContract. Concrete Repository
  implementations retain the RepositoryContract alias.
- Keep one cohesive class per file. Put protocols and interfaces in
  `contracts`, facades in `facades`, and module exceptions in that module's
  single `exceptions.py` file.
- Name application service-provider modules `service_provider.py` and their
  concrete classes `<Module>ServiceProvider`. Reserve `provider.py` for the
  generic container provider adapter. Name service factories `provide_<role>`.
- Keep routing names consistent: `route.py`, `group.py`, `action.py`, and
  `middleware.py`. The HTTP kernel owns FastAPI; `Application` does not.
- Facades belong in `titancore.facades` and remain thin proxies. `App`,
  `Auth`, `Gate`, `Cache`, `Config`, `Env`, `Hash`, `Storage`, `Log`, `Route`,
  `DB`, `Pipeline`, `Concurrency`, `Parallel`, `Validator`, and `AI` are the
  retained facades. Add facades for implemented modules only.
- Keep database responsibilities split by class: `database.py` owns the
  engine and migrations, `session.py` owns model writes and query entry
  points, and `query.py` owns SQLAlchemy statement building. PostgreSQL,
  Psycopg 3, pgvector, and Alembic remain the infrastructure boundary.
- API declarations belong in `routes/api.py`. Only the separate Console
  kernel loads `routes/console.py`; HTTP must not load it.
- Place unit tests in `tests/unit/<module>` and integration tests in
  `tests/integration/<module>`. Do not use intentional skips when a real
  boundary is available.
- Local PostgreSQL fixtures discover `titancore_test` on standard Unix
  sockets. `TITANCORE_TEST_DATABASE_URL` remains an explicit override for CI
  and non-standard environments.
- Local Redis fixtures discover `localhost:6379` or start a disposable
  `redis-server`. `TITANCORE_TEST_REDIS_URL` remains an explicit override for
  CI and non-standard environments.
- `make test-services` starts the declared pgvector PostgreSQL and Redis
  services. `make docker-test` runs `make check` in the Linux checks image.
  Keep Compose images, credentials, and container ports aligned with CI.
- AI checkpoint tests reuse a capable configured or discovered Redis;
  otherwise they probe the declared `redis` Compose service on loopback
  port `56379`. That image carries the JSON and search modules. Test
  fixtures do not spawn containers or load server modules.

## Development

- Inspect the current branch, worktree status, and nearby code before editing.
  Preserve uncommitted changes and other worktrees.
- Make the smallest cohesive change that satisfies the request.
- For meaningful runtime changes, write and run a focused failing test before
  implementation, then verify the retained behavior.
- Work in the assigned session. Use parallel agents only when the maintainer
  explicitly requests parallel work.
- Use `uv` for Python dependency management and GNU Make for repository
  checks. Do not edit `uv.lock` by hand.
- Do not commit, push, publish, release, deploy, or change hosted settings
  unless the current request explicitly authorizes it.

## Python standards

- Support Python 3.12 and later versions in the declared compatibility matrix.
- Use four-space indentation, UTF-8, LF, and a strict 80-column limit.
- Use absolute imports, explicit exports, complete type annotations, and
  `snake_case` names. Keep Ruff's naming checks enabled.
- Every Python module, class, function, method, fixture, and test needs a
  physically multi-line Google-style docstring.
- Comments explain non-obvious decisions, invariants, lifecycle, security, or
  error handling. Do not add comments that repeat the code.
- Keep Pyright strict. Limit `Any`, casts, and suppressions to narrow,
  documented dependency boundaries.

## Tests and quality gates

Preserve the quality thresholds and the fail-closed CI gate:

- At least 95% statement coverage.
- At least 90% branch coverage.
- At least 95% changed-source coverage.
- Strict Pyright and Ruff checks; maximum Python line length of 80 columns.

Use existing targets. `make check` is the standard local gate and `make ci`
runs the extended CI checks. Do not weaken thresholds, remove mandatory
jobs, skip failing checks, or claim results that did not run. Adapt checks
only when their former target no longer exists, while preserving their
purpose and independent visibility.

## Documentation and security

Keep published documentation, examples, package metadata, and navigation
consistent with verified runtime behavior. State clearly when functionality
is planned or unsupported. Use one concise roadmap and avoid duplicate
implementation assignments.

Treat configuration, tool inputs, external responses, and filesystem paths
as untrusted unless explicitly documented otherwise. Keep credentials and
private data out of source, tests, logs, and artifacts. Do not add paid
services or hosted infrastructure without explicit authorization.

Preserve the repository license, attribution, CI protections, branding, and
development tools. Do not rewrite Git history or remove historical refs.

## Application adaptation boundaries

Load only `config/**/*.yaml` during configuration bootstrap. Declarative
`!env [NAME, default]` references read the loaded Env repository. Keep class
references and callbacks in application wiring; never execute config files.

AuthServiceProvider owns guard and gate registration. The generic database
user provider and abstract User model live in auth; applications supply model
columns, credential fields, eligibility conditions, abilities and policies.
Do not restore a separate authorization service provider.

Schema and Blueprint delegate PostgreSQL DDL to SQLAlchemy and Alembic.
Migrator owns native command orchestration, Factory composes model defaults,
and Seeder resolves registered application seeders through the container.
Definitions and seed data remain in the application.

The Console kernel owns native argument parsing, command declarations and
application lifecycle. Commands use signatures and framework input/output
helpers. The application executable only composes the app and kernel.
Schema and Titan are implemented facades; keep them in `facades`.

Typed embeddings and rank fusion are reusable AI services. Keep product demo
behavior, prompts, source schemas, filters and citations in applications.

## Queue and event ownership

Taskiq Redis Streams owns job delivery, retries and acknowledgements. Keep
JSON payloads bounded, result metadata sanitized and native integrations
private. Register jobs through the canonical container. Blinker owns signal
registrations; event namespaces and listeners are application-owned. Reuse
Concurrency and Parallel rather than creating execution engines. Post-commit
publication must never imply an atomic database-and-broker transaction.
