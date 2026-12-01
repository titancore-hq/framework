# Documentation instructions

Follow the repository's canonical [`AGENTS.md`](../AGENTS.md) and its
published writing standards.

Tie capability claims to the runtime package and meaningful tests. Label
planned work clearly. Keep the Zensical theme, branding, deployment setup,
and navigation validator. Update `docs/zensical.toml` when pages change and
verify links with the documented navigation check.

Run `make docs-build`, `make docs-test`, `make prose-check`,
`make terminology-check`, and `make prose-test` after relevant documentation
changes.

Document the framework-shaped `Application` and `titanspan.container` APIs,
separate HTTP-kernel ownership, route-file conventions, and verified local
PostgreSQL and Redis discovery. Do not publish native resolver names as
application API.
