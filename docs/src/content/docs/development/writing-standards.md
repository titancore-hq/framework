---
title: Writing standards
---

Write clear, concise American English. Give each sentence one primary idea.
Prefer active voice and direct verbs. Keep procedural sentences near 20 words
and descriptive sentences near 25 words when accuracy permits.

Use the canonical terms in the
[glossary](/framework/development/glossary/). Preserve exact identifiers,
commands, URLs, and technical meaning. Explain non-obvious design decisions
without narrating code line by line.

Distinguish implemented and verified behavior from planned or unsupported
work. Use accurate examples that run against the current package and locked
dependencies. Update the Starlight sidebar in `docs/navigation.mjs` when
adding or removing pages.

Python docstrings follow PEP 257 and the Google-style convention. Each module,
class, function, method, fixture, and test has a physically multiline
docstring. Comments explain rationale, invariants, ownership, or recovery.

Vale checks documentation and Python prose. Warnings and suggestions are
advisory; error-level terminology and prohibited-expression findings must be
corrected. Use `make prose-check`, `make terminology-check`, and
`make prose-test` to run these checks.
