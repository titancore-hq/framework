# Roadmap

Titancore is moving to incremental, maintainer-led development. The previous
framework implementation has been preserved on the
`archive/pre-reset-2026-11-29` branch and `pre-reset-2026-11-29` tag. The
active roadmap has one development sequence; it does not make future features
available or promise delivery dates.

## Current foundation

The package provides application paths and lifecycle, a dotted configuration
repository, container provider composition, a FastAPI application boundary, and a
PostgreSQL integration using SQLAlchemy, Psycopg 3, pgvector, and Alembic. The
official API application skeleton demonstrates readiness and greeting
endpoints, configuration, dependency injection, tests, and local development
commands. The framework also provides Redis caching, password hashing,
local and S3-compatible storage, JWT authentication, authorization gates,
HTTP request and response adapters, and Pydantic schema validation. Pipelines compose sequential stages.
Native asyncio, thread, and process adapters execute independent work.
Events use application-local native signals. Durable JSON queues delegate
workers, retries and pending delivery to Taskiq Redis Streams.
Console commands share application lifecycle and expose migration, seeding
and environment setup. Schema declarations, model factories and seeders
delegate execution to SQLAlchemy and Alembic. YAML environment references read the bootstrapped Env repository.
AI agents support OpenAI and Anthropic, structured output, tools, and streamed
text. Workflows delegate graph execution and durable Redis checkpoints to
LangGraph. Public conversation history reuses those checkpoints.

## Next development sequence

1. Keep the framework and skeleton installation, runtime, and quality gates
   verified together.
2. Identify the next concrete application need through skeleton development.
3. Prefer a mature dependency as the implementation engine for new features.
4. Add only the framework conventions required to compose that dependency.
5. Test the behavior in isolation and through the skeleton where applicable.

Distributed background tasks, dedicated data-processing APIs, and full RAG/MCP
integrations remain future work. Typed embeddings and rank fusion are implemented;
checkpoint retention and distributed recovery remain tracked adaptation gaps. Redis persistence, eviction policy, traffic
limits, and deployment capacity remain application infrastructure concerns.
