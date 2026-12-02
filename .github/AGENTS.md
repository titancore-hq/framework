# GitHub configuration instructions

Follow the repository's canonical [`AGENTS.md`](../AGENTS.md). Preserve the
independently visible CI checks and fail-closed `ci-gate`. Keep workflow
permissions minimal, actions pinned, and required checks mandatory.

Update workflow commands when implementation scope changes. Do not remove a
quality purpose, weaken a gate, or bypass branch protections.

Keep the public container boundary free of native resolver names. CI should
continue to exercise real application-container integration and may provide
`TITANCORE_TEST_DATABASE_URL` explicitly; local tests discover the standard
PostgreSQL socket automatically.
