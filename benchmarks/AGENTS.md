# Benchmark instructions

Follow the repository's canonical [`AGENTS.md`](../AGENTS.md). Benchmarks
must use retained runtime behavior, record their workload, and avoid brittle
shared-runner thresholds. Do not make performance claims from async syntax
or architecture alone.

Measure the public `titancore.container` boundary and application lifecycle;
do not benchmark or expose the delegated resolver as a separate public API.
