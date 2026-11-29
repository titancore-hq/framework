---
title: Titanspan
template: splash
hero:
  title: Titanspan
  tagline: Engineer beyond limits.
  actions:
    - text: Get started
      link: /framework/getting-started/installation/
      variant: primary
    - text: Explore the foundation
      link: /framework/foundation/
      variant: minimal
---

Titanspan is an opinionated, async-first Python framework for agentic AI,
stateful workflows, orchestration, and concurrent data processing. It aims
to make applications expressive and consistent by composing proven Python
libraries.

## Current status

Titanspan is in early development. The active framework provides a minimal
application lifecycle, path resolution, Pydantic Settings integration,
Dishka dependency injection, and a FastAPI application boundary. The official
application skeleton demonstrates this foundation in a working HTTP app.

Database, queues, authentication, and other feature modules are not part of
the current framework. Planned capabilities are not available APIs.

## Start here

- [Install the framework from source](/framework/getting-started/installation/).
- [Run the Hello World example](/framework/getting-started/hello-world/).
- [Read the application foundation guide](/framework/foundation/).
- [Understand dependency ownership](/framework/architecture/).
- [See current development status](/framework/development/roadmap/).

## Development

The project keeps its quality standards and development tooling. Start with
`uv sync --locked`, then use `make check` for the standard gate and `make ci`
for the extended checks. The MIT licensed repository is available on
[GitHub](https://github.com/titanspan/framework).
