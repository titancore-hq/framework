# Contributing to Titancore

Titancore is in early development and is maintained through focused,
incremental changes. The official application skeleton is the primary
consumer of framework APIs.

## Development setup

Requirements: Python 3.12 or later, uv, GNU Make, Node.js 22.23.4 or later,
npm for documentation browser checks, and Docker Engine with Compose for
container checks.

```sh
uv sync --locked --all-groups
make help
make check
```

If PostgreSQL and Redis are not already available, start the same services as
CI with `make test-services` and export the URLs shown in the
[testing guide](docs/content/testing/index.md). Or run the gate inside the
Linux checks image with `make docker-test`. Stop the services with
`make docker-down`.

Run `make ci` for security audits, the Zensical build and browser checks,
package build and installation checks, Docker verification, and pre-commit.
`make docs` serves the site locally. `make docs-build` and `make docs-test`
verify the built site and browser behavior.

## Scope and architecture

Start from a concrete application requirement. Check whether a mature library
already provides the behavior. Prefer delegation, a narrow adapter, and
application composition. Do not add speculative APIs, placeholders, or
dependencies for planned functionality.

Keep feature implementations out of the skeleton when they belong to the
framework. Demonstrate new framework capabilities in the skeleton when
useful. Keep both repositories installable and verify them together when a
change crosses their boundary.

## Testing and quality

Write a focused failing test before a meaningful behavior change, then
implement the smallest cohesive fix. Use real libraries for integration
tests. Run applicable checks and report only observed results.

Required thresholds are 95% statement coverage, 90% branch coverage, and 95%
changed-source coverage. Ruff, strict Pyright, an 80-column source limit,
security scans, package verification, documentation checks, and the
fail-closed CI gate remain required. Do not lower a gate or weaken an
assertion to make work pass.

Follow the [engineering standards](docs/content/development/standards.md),
[writing standards](docs/content/development/writing-standards.md),
and [glossary](docs/content/development/glossary.md). Preserve the
MIT license and existing attribution.

## Issues and pull requests

Search existing issues and discussions before filing a new request. Keep
proposals concrete and narrow. Pull requests should explain the use case,
dependency choice, tests, documentation, and remaining limitations.

By contributing, you agree that your contribution is licensed under the
project's MIT License.
