# Runtime package instructions

Follow the repository's canonical [`AGENTS.md`](../../AGENTS.md). This file
applies to runtime package code.

The current runtime package contains the public entry point, Foundation,
application repositories, and dependency integration. Keep application
composition small. Delegate dependency graph behavior and resource cleanup to
Dishka, configuration file parsing to PyYAML, and ASGI behavior to FastAPI and
Starlette. The application skeleton owns HTTP kernel instantiation.
Do not add a competing registry or implement planned feature modules without
a focused maintainer request.

Keep imports absolute, APIs typed, exports explicit, and docstrings physically
multi-line. Runtime dependencies must support behavior implemented in this
package. Add focused tests for lifecycle and dependency boundaries.
