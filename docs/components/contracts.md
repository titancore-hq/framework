# Contracts

Contracts define typed boundaries between framework components and native
dependencies. Each domain owns its canonical contract definitions.

Contracts describe expected behavior. Their presence does not prove that a
runtime feature exists or that an implementation satisfies the behavior.

## Package layout

Use the package owned by the component. The top-level
`titanspan.contracts` package re-exports the same contract objects.

```python
from titanspan.contracts.container import ExecutionScope, ServiceContainer
from titanspan.contracts.workflows import WorkflowGraph
```

Contracts cover agents, AI, authentication, cache, collections, concurrency,
configuration, console, database, events, and filesystem.

Other contracts cover foundation, hashing, HTTP, logging, pipeline, queue,
routing, support, tools, validation, and workflows.

Memory, retrieval, MCP, and checkpoints live under their owning components.

## Dishka boundary

The container contract describes Titanspan's fluent registrations and typed
resolution. Dishka owns dependency graph construction and resource cleanup.

```python
from titanspan.contracts.container import ServiceContainer

async def resolve[ServiceT](
    container: ServiceContainer,
    service: type[ServiceT],
) -> ServiceT:
    return await container.make(service)
```

`Scope` re-exports Dishka's native scope type. `ExecutionScope` describes one
live resolver. The contract does not define another dependency engine.

Foundation providers register through the application-bound container.
Their `register()` hook runs before Dishka builds the application graph.
Their asynchronous `boot()` hook runs after the graph becomes available.

## Native AI boundaries

AI model, embedding, agent, memory, workflow, tool, and retrieval contracts
use structural protocols. Native model and graph results remain available.

The AI contract package does not import or initialize model providers. It
does not open model clients or network connections.

Memory records use PostgreSQL-backed services. Namespace identity and access
policies remain application responsibilities.

Retrieval and MCP contracts describe configured services. Request data cannot
select server URLs, executable commands, or unauthorized document sources.

## Stability

The fluent Container, execution scope, Foundation provider, and core component
protocols describe the supported framework boundaries.

Some archived extensions remain experimental contracts. These include the
generic database query-builder surface and Queue chain and batch helpers.
They do not imply runtime support or require current native adapters to
implement those operations.

Runtime protocol checks confirm member presence only. Use behavioral tests to
verify lifecycle, cancellation, isolation, ordering, and native integration.
