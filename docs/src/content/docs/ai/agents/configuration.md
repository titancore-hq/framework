---
title: Agent configuration
---

Use `bootstrap()` to register agent services. Supply your usual
`ModelProvider` or register a native `BaseChatModel` in the application.
The agent resolves the shared model when it starts. Set the declaration's
`model` to a native model object or a LangChain model identifier to
override the default. Register `AgentProvider()` when you compose a bare
`Application` instead of using the standard bootstrap.

Set `response_format` to a schema class or a supported LangChain strategy.
Read the resulting `structured_response` in the native output state.

## Durable state

Register `MemoryProvider` and set `memory = True` to expose PostgreSQL
memory to native tools. Install the store schema during infrastructure
setup. Use the existing semantic index and embeddings when configured.

Register `CheckpointProvider` and set `checkpointing = True` for Redis
conversation state. Prepare the saver with `asetup()`. Use a dedicated
checkpoint Redis service with persistence and separate cache and queue
services. Pass an authorized `user_id` and `thread_id` on each call.

```python
from langgraph.types import Command

await ResearchAgent.run(
    Command(resume=answer),
    user_id=authorized_user_id,
    thread_id=authorized_thread_id,
)
```

Pass a native resume command when the graph interrupts. Pass another
message with the same identifiers to continue a conversation. Titanspan
includes the agent declaration and user identity in each checkpoint key.

Resolve the identity from authentication. Authorize any existing thread
before passing its identifier. Direct native graph access leaves
checkpoint configuration and runtime context to the caller.
