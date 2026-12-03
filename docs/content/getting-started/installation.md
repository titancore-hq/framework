---
title: Installation
---

Titancore is under active development. Install a published version with
`pip install titancore`. Use the repository's locked environment for
framework development.

## Requirements

- Python 3.12 or later.
- [uv](https://docs.astral.sh/uv/) for Python environments and dependencies.
- GNU Make for the canonical development commands.
- Node.js 22.23.4 or later for documentation browser checks.
- Docker Engine with Compose for container verification.

The standard runtime includes the PostgreSQL driver, SQLAlchemy, pgvector,
and Alembic. Applications that use database sessions need PostgreSQL. Models
with vector columns also need the pgvector extension installed on that server.

## Set up the framework repository

```sh
git clone https://github.com/titancore-hq/framework.git
cd framework
uv sync --locked --all-groups
```

Run the checks before making changes:

```sh
make check
make ci
```

`make check` covers local code quality, types, policy, tests, and coverage.
`make ci` also runs security audits, documentation browser checks, package
build verification, container checks, and pre-commit hooks.

The application skeleton is the practical consumer of framework APIs. Its
README documents how to install the exact framework revision it verifies and
start its working ASGI application.
