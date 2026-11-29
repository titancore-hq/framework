---
title: Writing standards
---

Write clear, concise American English. Give each sentence one primary idea.
Use active voice and direct verbs where practical. Use the imperative mood
for instructions. Limit procedural sentences to 20 words and descriptive
sentences to 25 words. These conventions draw on ASD-STE100.

Use the canonical terms in the
[glossary](glossary.md). Preserve exact identifiers,
commands, URLs, and technical meaning. Explain non-obvious design decisions
without narrating code line by line.

Distinguish implemented and verified behavior from planned or unsupported
work. Use accurate examples that run against the current package and locked
dependencies. Update the Zensical navigation in `zensical.toml` when
adding or removing pages.

Python docstrings follow PEP 257 and the Google-style convention. Each module,
class, function, method, fixture, and test has a physically multiline
docstring. Comments explain rationale, invariants, ownership, or recovery.

Vale checks documentation and Python prose. Sentence length, canonical terms,
and prohibited expressions have blocking rules. Spelling and passive voice
findings remain advisory. Use `make prose-check`, `make terminology-check`, and
`make prose-test` to run these checks.
