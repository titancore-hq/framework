# Titanspan

**Engineer beyond limits.**

[![CI](https://github.com/titanspan/framework/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/titanspan/framework/actions/workflows/ci.yml)
[![Security](https://github.com/titanspan/framework/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/titanspan/framework/actions/workflows/security.yml)
[![Documentation](https://github.com/titanspan/framework/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/titanspan/framework/actions/workflows/docs.yml)

Titanspan is an opinionated, async-first Python application framework for
agentic AI, stateful workflows, orchestration, and concurrent data
processing. It provides expressive conventions and application composition
over established Python libraries.

The project is in early development. The retained foundation provides
application paths and lifecycle, Pydantic Settings integration, Dishka
dependency injection, and a FastAPI application boundary. The official
[application skeleton](https://github.com/titanspan/titanspan) uses this
foundation to serve a welcome page and health endpoint. Framework providers
also expose a shared HTTPX client, a SQLAlchemy pool, request-scoped
sessions, and a Redis client.

Applications own their database models, migrations, and authentication.
Install the optional `ai` extra to compose native LangChain and LangGraph
services. See the [application foundation guide](docs/src/content/docs/foundation/index.md)
and [roadmap](ROADMAP.md). The previous implementation is preserved on
the `archive/pre-reset-2026-11-29` branch and `pre-reset-2026-11-29` tag.

## Install from source

Python 3.12 or later and [uv](https://docs.astral.sh/uv/) are required.
Titanspan is not published to PyPI yet.

```sh
git clone https://github.com/titanspan/framework.git
cd framework
uv sync --locked --all-groups
```

## Run the example

```sh
uv run uvicorn --app-dir examples/hello-world app:app --reload
```

Open `http://127.0.0.1:8000/`. The example registers a Dishka provider and
injects its service into a FastAPI route. FastAPI and Starlette own routing
and ASGI behavior.

## Development

```sh
make help
make check
make ci
```

`make check` runs the standard lint, format, type, test, and coverage gate.
`make ci` also verifies security, package build, installed-package smoke,
Docker, documentation browser tests, and pre-commit checks. See
[CONTRIBUTING.md](CONTRIBUTING.md) for setup and workflow details.

## Architecture

The design priority is to delegate infrastructure to mature libraries, adapt
only at useful application boundaries, compose through the framework
lifecycle, and extend only for demonstrated needs. The framework uses Dishka
for dependency resolution, Pydantic Settings for configuration, and FastAPI
with Starlette for HTTP applications.

## Citation

If you use Titanspan in academic research, publications, or software
projects, please consider citing it:

```bibtex
@software{thayananthajothy_titanspan,
  author = {Thayananthajothy, Jerome},
  title = {Titanspan},
  url = {https://github.com/titanspan/framework},
  license = {MIT}
}
```
