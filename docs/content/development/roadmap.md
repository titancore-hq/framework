---
title: Development roadmap
---

Titancore is transitioning from broad framework implementation to
incremental, maintainer-led development. The previous implementation is
preserved under the `archive/pre-reset-2026-11-29` branch and
`pre-reset-2026-11-29` tag.

## Current foundation

The active framework provides application paths and lifecycle, an application
configuration repository, container providers, a FastAPI application boundary,
and a PostgreSQL database integration using SQLAlchemy, Psycopg 3, pgvector,
and Alembic. The official skeleton exercises the application foundation with
a working HTTP app. Hashing supports Argon2id and bcrypt. Filesystem disks
support local storage and S3-compatible endpoints, including R2.
Authentication supports JWT bearer tokens on API routes. Authorization
uses application-defined abilities and model policies. HTTP adapters expose
requests, uploads, and response factories over the ASGI host. Validation
uses Pydantic models and constraints with API field errors. Pipelines
compose sequential stages; native asyncio, threads, and processes run
independent jobs.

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
