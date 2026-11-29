# Test instructions

Follow the repository's canonical [`AGENTS.md`](../AGENTS.md) and the
development standards in the documentation site.

Tests must verify implemented behavior. Use Pytest, real Dishka providers,
and FastAPI requests for the application integration boundary. Keep tests
deterministic, isolated, and free of paid services or live AI calls. Every
test, fixture, class, and module needs a physically multi-line Google-style
docstring and complete annotations.

Preserve the independent 95% statement, 90% branch, and 95% changed-source
coverage requirements. Do not retain feature tests for removed modules or
weaken assertions to improve a score.
