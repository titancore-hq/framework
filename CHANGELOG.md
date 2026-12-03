# Changelog

This changelog lists notable Titancore changes.

## 0.1.0

The initial release provides an async application foundation, an API host,
PostgreSQL and Redis integrations, and provider-backed AI workflows.
Dedicated data-processing APIs and unattended queue crash recovery are not
part of this release.

- Add multi-column schema inspection, quoted Console commands, and streaming
  regression tests for backpressure and failures after response headers.

- Load YAML-only configuration with explicit environment references.
- Add application events, Redis job dispatch, bounded workers and finite JSON
  results. Keep native claim-lock recovery limitations explicit.
- Add migration invocation batches, factory callbacks and relationships,
  schema inspection, programmatic Console calls and worker signal cleanup.
- Expose native garbage collection and collect once after application cleanup.

- Add Pydantic validation outcomes, an application factory and facade, and
  request validation with 422 field error responses.

- Integrate immutable pipelines with application container resolution and a
  facade. Add native asyncio concurrency and thread/process parallel execution.
- Repair container registration recovery, request scope injection, facade
  ownership, typed configuration, and resource cleanup.


- Standardize contract aliases and exports, explicitly implement database
  contracts, and consolidate fluent callback validation and proxy ownership.


- Add request-scoped HTTP adapters, uploads integrated with storage, and
  response factories for JSON, downloads, streams, redirects, and empty bodies.


- Add JWT authentication, application-owned account providers, scoped API
  middleware, and authorization gates with abilities and model policies.


- Add application-owned hashing and filesystem services, contracts, and
  facades. Hashing supports Argon2id and bcrypt. Disks support local and
  S3-compatible storage, including R2.


- Resolve facades and controller providers from the active application scope.
- Use `RoutingServiceProvider`, `Env.normalize()`, `DB.session()`,
  `session.query()`, `Log.channel()`, `Cache.remember_forever()`, and
  `Stringable.is_match()` as the canonical APIs.
- Await `Cache.repository()` and `DB.database()` to resolve their
  application-owned resources. Configure Alembic through the concrete
  database adapter.
- Isolate Redis namespaces that contain delimiters and keep existing tagged
  integer values usable as counters.

- Reset the active framework to a minimal application, configuration,
  dependency injection, and FastAPI composition foundation.
- Archive the previous implementation on
  `archive/pre-reset-2026-11-29` with the annotated tag
  `pre-reset-2026-11-29`.
- Replace feature-completion objectives with incremental, maintainer-led
  development centered on the official application skeleton.
