# Roadmap

Titanspan is moving to incremental, maintainer-led development. The previous
framework implementation has been preserved on the
`archive/pre-reset-2026-11-29` branch and `pre-reset-2026-11-29` tag. The
active roadmap has one development sequence; it does not make future features
available or promise delivery dates.

## Current foundation

The package provides application paths and lifecycle, a dotted configuration
repository, container provider composition, a FastAPI application boundary, and a
PostgreSQL integration using SQLAlchemy, Psycopg 3, pgvector, and Alembic. The
official application skeleton demonstrates a working welcome and health
endpoint, configuration, dependency injection, tests, and local development
commands. The framework also provides Redis caching, password hashing,
local and S3-compatible storage, JWT authentication, authorization gates,
HTTP request and response adapters, and Pydantic schema validation. Pipelines compose sequential stages.
Native asyncio, thread, and process adapters execute independent work.

## Next development sequence

1. Keep the framework and skeleton installation, runtime, and quality gates
   verified together.
2. Identify the next concrete application need through skeleton development.
3. Prefer a mature dependency as the implementation engine for new features.
4. Add only the framework conventions required to compose that dependency.
5. Test the behavior in isolation and through the skeleton where applicable.

Agentic workflows, distributed tasks, and data
processing are project interests. They remain planned until the maintainer
selects a specific use case and dependency integration.
