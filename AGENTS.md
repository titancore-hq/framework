# Titanspan Agent Instructions

This file is the canonical guidance for optional AI assistance in this
repository. Read it before making changes. Keep work focused on the user's
request and the current implementation.

## Project

Titanspan is an opinionated, async-first Python application framework for
agentic AI, stateful workflows, orchestration, and concurrent data
processing. It aims to provide consistent conventions and application
composition over established Python libraries.

The runtime exposes `Application`, a Laravel-shaped container facade, an
application-owned configuration repository, Dishka integration, and an async
PostgreSQL database integration using SQLAlchemy, Psycopg 3, pgvector, and
Alembic. `Application` resolves its root, loads environment and YAML
configuration, and manages the container lifecycle. The application skeleton
instantiates the separate HTTP kernel. Database resources integrate through an
explicit Dishka provider. Queues, AI workflows, and data-processing modules
remain future work.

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

`Application` exposes Laravel-shaped registration methods over the delegated
resolver. It does not own a second service registry or a dependency-resolution
engine. Path helpers accept trusted application paths and do not validate
untrusted input.

Database support is limited to PostgreSQL with the Psycopg 3 driver and the
pgvector extension. SQLAlchemy and Alembic own ORM and migration mechanics;
Titanspan supplies a small fluent query adapter and Dishka lifecycle provider.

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
