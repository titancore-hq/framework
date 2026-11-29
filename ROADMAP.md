# Roadmap

Titanspan is moving to incremental, maintainer-led development. The previous
framework implementation has been preserved on the
`archive/pre-reset-2026-11-29` branch and `pre-reset-2026-11-29` tag. The
active roadmap has one development sequence; it does not make future features
available or promise delivery dates.

## Current foundation

The framework provides application paths, settings, lifecycle, and a
FastAPI host. Dishka providers manage native HTTPX, PostgreSQL, and Redis
resources. The optional `ai` extra selects packages for application-owned
models, workflows, retrieval, MCP tools, and background jobs.

## Next development sequence

1. Keep the framework and skeleton installation, runtime, and quality gates
   verified together.
2. Identify the next concrete application need through skeleton development.
3. Prefer a mature dependency as the implementation engine.
4. Add only the framework conventions required to compose that dependency.
5. Test the behavior in isolation and through the skeleton where applicable.

Agentic workflows, distributed tasks, concurrency utilities, and data
processing are project interests. They remain planned until the maintainer
selects a specific use case and dependency integration.
