# Test instructions

Follow the repository's canonical [`AGENTS.md`](../AGENTS.md) and the
development standards in the documentation site.

Tests must verify implemented behavior. Use Pytest, real container providers,
and FastAPI requests for the application integration boundary. Keep tests
deterministic, isolated, and free of paid services or live AI calls. Every
test, fixture, class, and module needs a physically multi-line Google-style
docstring and complete annotations.

Preserve the independent 95% statement, 90% branch, and 95% changed-source
coverage requirements. Do not retain feature tests for removed modules or
weaken assertions to improve a score.

Separate tests by module under `tests/unit/<module>` and
`tests/integration/<module>`, with repository and CI checks under
`tests/unit/infrastructure`. Exercise the public `titanspan.container` API;
do not import native resolver classes in application-facing tests. PostgreSQL
fixtures discover the local `titanspan_test` database on standard Unix
sockets and honor `TITANSPAN_TEST_DATABASE_URL` when explicitly supplied.
