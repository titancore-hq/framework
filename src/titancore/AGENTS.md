# Runtime package instructions

Follow the repository's canonical [`AGENTS.md`](../../AGENTS.md). This file
applies to runtime package code.

The current runtime package contains the public entry point, Foundation,
application repositories, and dependency integration. Keep application
composition small. Delegate dependency graph behavior and resource cleanup to
the configured resolver, configuration file parsing to PyYAML, and ASGI
behavior to FastAPI and Starlette. The application skeleton owns HTTP kernel
instantiation.
Do not add a competing registry or implement planned feature modules without
a focused maintainer request.

The `titancore.container` package is the sole public container and provider
boundary. Keep native resolver classes and FastAPI integration objects private
to their owning runtime modules. Do not restore a top-level dependency adapter
module. Application code uses framework-owned provider, scope, and injection
names.
Keep the HTTP kernel in `foundation/http/kernel.py`; `Application` remains
HTTP-agnostic and the skeleton owns kernel instantiation.
Alias wrapped upstream HTTP classes with the Base prefix, such as
BaseRequest and BaseResponse. Public HTTP exports retain framework names.

Keep facade classes in `titancore.facades` and make them thin proxies over
application-owned services. The retained facades are `App`, `Auth`, `Gate`,
`Cache`, `Config`,
`Env`, `Hash`, `Storage`, `Log`, `Route`, `DB`, `Pipeline`, `Concurrency`, `Parallel`, `Validator`, and `AI`. Use the active application
scope for facade access during HTTP requests.

Name application service-provider modules `service_provider.py` and concrete
classes `<Module>ServiceProvider`. Keep `container/provider.py` reserved for
the generic public provider adapter.

Use module-qualified names for repository contracts, such as
`ConfigRepository` and `CacheRepository`, and name their implementations
`Repository` within each module. Routing filenames describe the domain
object. Role suffixes distinguish `RouteDefinition` and `RouteGroupBuilder`
from the `Route` facade. Use American spelling in public names.

Use `shutdown()` for application and container lifecycle cleanup. Resource
owners use `close()`, with the method signature indicating whether callers
await it. The database integration uses `dispose()` for its engine.

Keep the database split cohesive: `database.py` owns the SQLAlchemy engine and
Alembic configuration, `session.py` owns model writes and query entry points,
and `query.py` owns fluent SQLAlchemy statements. Do not put multiple public
classes in one runtime module.

Keep imports absolute, APIs typed, exports explicit, and docstrings physically
multi-line. Runtime dependencies must support behavior implemented in this
package. Add focused tests for lifecycle and dependency boundaries.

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
Schema and Artisan are implemented facades; keep them in `facades`.

Typed embeddings and rank fusion are reusable AI services. Keep product demo
behavior, prompts, source schemas, filters and citations in applications.

## Queue and event ownership

Taskiq Redis Streams owns job delivery, retries and acknowledgements. Keep
JSON payloads bounded, result metadata sanitized and native integrations
private. Register jobs through the canonical container. Blinker owns signal
registrations; event namespaces and listeners are application-owned. Reuse
Concurrency and Parallel rather than creating execution engines. Post-commit
publication must never imply an atomic database-and-broker transaction.
