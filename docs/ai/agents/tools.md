---
title: Agent tools
---

Use `titanspan.tools.tool` to declare a native LangChain tool. Set the
agent's `tools` to a sequence of approved tools or callables.

```python
from titanspan.agents import Agent
from titanspan.tools import tool


@tool
async def research_status() -> str:
    """Return the research service status."""
    return "ready"


class ResearchAgent(Agent):
    instructions = "Check the service before answering."
    tools = (research_status,)
```

Use native tools from configured MCP servers or compose retrieval tools
with the PostgreSQL vector store. Keep MCP commands and URLs in trusted
configuration. Apply document access filters inside retrieval tools.

A tool can accept native `ToolRuntime` from `langchain.tools`. Typed
runtime context contains the application-authorized user ID and the
memory namespace when memory is enabled. Use `runtime.store` with
`runtime.context.memory_namespace` for memory reads and writes.
The model cannot supply the runtime context as a tool argument.

Tool code is trusted application code. It must enforce record access
and use the supplied namespace when it reads or writes memory. No tool
is enabled by default.
