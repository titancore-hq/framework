---
title: AI
---

Titancore composes OpenAI and Anthropic model adapters, LangGraph agents and
workflows, and application-owned framework services. Provider SDKs own HTTP
protocols, tools use native schema validation, and LangGraph owns scheduling
and checkpoint serialization.

## Application composition

Register `CacheServiceProvider`, `ConcurrencyServiceProvider`,
`ParallelServiceProvider`, and `AIServiceProvider` explicitly. Bootstrap the
application before resolving services. The application lifecycle closes AI
adapters before their borrowed framework resources.

Configure `config/ai.yaml` with the provider models your application uses:

```yaml
default: openai
concurrency: 16
providers:
  openai:
    model: your-openai-model
  anthropic:
    model: your-anthropic-model
```

Provider keys come from the loaded `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`
environment values unless explicitly configured. Keep credentials out of
source files. Model calls use your provider account.

## Agents and conversation history

Inside an application lifecycle, the facade returns independent fluent
builders:

```python
from titancore.facades import AI

agent = (await AI.agent("support")).instructions("Answer clearly.")
agent = agent.for_thread("conversation-id")
response = await agent.prompt("Hello")

history = await AI.conversation("support", "conversation-id")
messages = await history.messages()
await history.forget()
```

`using(provider, model)`, `tools(callbacks)`, and `schema(PydanticModel)` return
new configurations. `stream(text)` yields assistant text. `map(prompts)` accepts
sync or async iterables and processes bounded batches. `batch(prompts)` collects
ordered results. Turns in a single threaded map run sequentially. Applications
must serialize other concurrent turns that target the same conversation.

Tools can be annotated functions, callable objects, or classes with `handle`.
Names must be unique within one agent. Class constructors use the application
container. Pass request-scoped tool instances from their request context.
Blocking tools use the existing thread driver. Application authorization and
validation errors retain their framework handling.

Conversation readers expose user and assistant text through contracts. They
omit tool internals and provider metadata. Session ownership, listings,
citations, and retained business records belong to application models.

## Workflows

`await AI.workflow(name, StateSchema)` builds a typed workflow. Use `step` for
a linear sequence, or `node`, `start_at`, `connect`, `branch`, and `finish_at`
for an explicit graph. These modes cannot be mixed. `run` starts an execution;
`state` reads its checkpoint, and `resume` continues pending work.
`pause_before` selects interruption points. `stream` yields node updates;
`events` yields explicit application events emitted by workflow steps.

`map` accepts lazy sync or async inputs paired with thread identifiers.
`batch` retains named results. `parallel_step` delegates blocking or CPU work
to the framework thread or process driver. Process callbacks and their data
must be picklable; live containers, sessions, and clients stay in their owner.

## Persistence and capacity

Durable workflows and persistent conversations require RedisJSON and
RediSearch on Redis database zero. The existing Redis cache repository owns
the connection. Checkpoint keys survive ordinary cache flushes. Configure
Redis persistence and eviction policy for the deployment's durability needs.
Tests verify checkpoint recovery across application restarts, not host loss.

The AI concurrency setting bounds each batch and its shared HTTP pool.
It does not establish a deployment traffic guarantee or a distributed worker
queue. Measure application throughput and set ingress limits for the actual
workload. RAG and MCP tool integrations are not implemented.
