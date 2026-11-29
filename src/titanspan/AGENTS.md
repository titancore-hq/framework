# Runtime package instructions

Follow the repository's canonical [`AGENTS.md`](../../AGENTS.md). This file
applies to runtime package code.

Keep application composition in Foundation and Dishka integration in
Container. Put service providers in their owning components. The
`titanspan.facades` package exposes scoped developer conveniences.
Delegate execution and resource management to the selected libraries.

Keep imports absolute, APIs typed, exports explicit, and docstrings physically
multi-line. Runtime dependencies must support behavior implemented in this
package. Add focused tests for lifecycle and dependency boundaries.
