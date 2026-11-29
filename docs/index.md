---
title: Titanspan
---

Engineer beyond limits.

Titanspan is an opinionated, async-first Python framework for agentic AI,
stateful workflows, orchestration, and concurrent data processing. It aims
to make applications expressive and consistent by composing proven Python
libraries.

## Current status

Titanspan is in early development. The active framework provides a minimal
application lifecycle, path resolution, Pydantic Settings integration,
Dishka dependency injection, and a FastAPI application boundary. The official
application skeleton demonstrates this foundation in a working HTTP app.

The framework also provides database, cache, authentication, queue,
and AI integrations. See the foundation guide for setup and native access.

## Start here

- [Install the framework from source](getting-started/installation.md).
- [Run the Hello World example](getting-started/hello-world.md).
- [Read the application foundation guide](foundation/index.md).
- [Understand dependency ownership](architecture/index.md).
- [See current development status](development/roadmap.md).

## Development

The project keeps its quality standards and development tooling. Start with
`uv sync --locked`, then use `make check` for the standard gate and `make ci`
for the extended checks. The MIT licensed repository is available on
[GitHub](https://github.com/titanspan/framework).
