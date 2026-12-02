# AI integration instructions

Follow the canonical [`AGENTS.md`](../../../AGENTS.md). Keep the root manager
as composition over agents, workflows, provider adapters, tools, memory, and
checkpoints. Put interfaces in `titancore.contracts.ai` and the facade in
`titancore.facades`.

LangChain and LangGraph own agent loops, graph execution, tool schemas, and
checkpoint serialization. Native asyncio and framework concurrency/parallel
services own execution capacity. Do not add a scheduler, resolver, provider
registry, or alternate cache backend.

Reuse the application cache connection for Redis checkpoints. Checkpoint keys
must remain outside ordinary cache flush and expiration namespaces. Native
clients stay private to their owning integration. Process jobs receive only
picklable callbacks and data, never containers or live provider connections.

Application tool constructors resolve through the framework container. Reuse
support class resolution, configuration, environment, logging, HTTP validation,
authentication, authorization, database, and filesystem boundaries. Keep
application-specific prompts, role policies, citations, and source schemas in
the application.
