---
title: Continuous integration
---

GitHub Actions keeps code quality, tests, security scans, packaging, runtime,
container, and documentation checks visible. A fail-closed `ci-gate` requires
every mandatory job to finish successfully.

## Local commands

```sh
uv sync --locked --all-groups
make check
make ci
```

`make check` covers Ruff linting and formatting, strict Pyright, Python
standards, import boundaries, public API policy, repository configuration,
unit and integration tests, and coverage. `make ci` adds dependency and
license audits, secret scanning, package validation, the Zensical build and
browser checks, Docker, and pre-commit.

## Local services and containers

Docker Compose declares the same PostgreSQL with pgvector and Redis images,
credentials, and container ports as the integration job. The host mappings
use 55432 and 56379 so they do not collide with a developer's existing
servers. Either start the services for host-based runs or run the standard
quality gate inside the Linux checks image:

```sh
# Host tools against the declared services.
make test-services
export TITANCORE_TEST_DATABASE_URL=postgresql+psycopg://a:b@localhost:55432/d
export TITANCORE_TEST_REDIS_URL=redis://localhost:56379/15
make check

# Or run the same gate inside the checks image.
make docker-test
make docker-down
```

`make test-services` starts the declared services on loopback ports and waits
for their health checks. `make docker-test` builds the `checks` stage, mounts
the repository, waits for the services, and runs `make check` with the
container URLs exported. Run `make docker-build` after dependency changes.
`make docker-down` removes the containers and cached tool volumes; run it
after changing a pinned tool version so the next run refreshes those tools.
Pass a target to the container directly, such as
`docker compose --profile testing run --rm checks make unit-test`, to run one
check in isolation.

The CI workflow keeps its native `services:` block. Keep its images,
credentials, and container ports aligned with `compose.yaml`; a unit test
enforces this contract.

The current workflow also verifies the package on supported Python versions,
builds a wheel and source archive, installs the wheel outside the repository,
and tests a real FastAPI request with container injection.

## Thresholds

- Statement coverage: 95% minimum.
- Branch coverage: 90% minimum.
- Changed-source coverage: 95% minimum.
- Python source line length: 80 characters maximum.
- Pyright: strict mode.

CI must fail when a required job is missing, skipped, cancelled, or fails.
When the active code changes, update affected check scope while retaining the
purpose and rigor of each applicable gate.
