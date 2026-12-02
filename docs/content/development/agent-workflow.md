---
title: Development workflow
---

Titancore is maintained through a focused, human-led workflow. AI tools are
optional and follow the repository's canonical `AGENTS.md` instructions.

## Before a change

1. Read the request and inspect `git status`.
2. Read the relevant source, tests, documentation, and current commands.
3. Check whether an established dependency already provides the required
   behavior.
4. Define the smallest change that solves the concrete requirement.

## Make and verify a change

For a meaningful behavior change, write a focused test and confirm it fails
for the expected reason. Implement the smallest cohesive change and run the
test again. Update user documentation when public behavior changes.

Use the existing `uv` lock and Make targets. Run `make check` for the regular
gate. Run `make ci` before proposing a complete change. Do not lower coverage,
skip a check, or report checks that did not run.

## Review

Review the full diff for behavior, package metadata, documentation, test
quality, dependency changes, and accidental development files in the wheel.
Keep examples executable. State any unresolved limitation in the handover.
