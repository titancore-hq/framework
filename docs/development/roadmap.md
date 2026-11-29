---
title: Development roadmap
---

Titanspan is transitioning from broad framework implementation to
incremental, maintainer-led development. The previous implementation is
preserved under the `archive/pre-reset-2026-11-29` branch and
`pre-reset-2026-11-29` tag.

## Current foundation

The framework provides application paths, settings, lifecycle, and a
FastAPI host. Dishka providers manage native HTTPX, PostgreSQL, and Redis
resources. The optional `ai` extra selects packages for application-owned
models, workflows, retrieval, MCP tools, and background jobs.

## Development sequence

1. Keep the framework package, skeleton, docs, and quality gates installable
   and verified together.
2. Use the skeleton to identify a concrete application requirement.
3. Select and verify a mature dependency for the underlying capability.
4. Add only the framework integration needed by that use case.
5. Document and test the behavior in the framework and skeleton.

AI workflows, background tasks, distributed execution, and data processing
are long-term interests. They remain planned until a concrete application
need and a verified dependency integration are accepted.
