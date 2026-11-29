---
title: Agents
---

Use the optional `titanspan[ai]` profile to run agents. Declare agents
as application-owned classes. LangChain builds the graph, selects tools,
and runs the agent through LangGraph.

```python
from titanspan.agents import Agent


class ResearchAgent(Agent):
    instructions = "Answer using available evidence."


async with app.scope():
    result = await ResearchAgent.run("Summarize the evidence.")
```

Import `Agent` from `titanspan.facades` to call
`await Agent.run(ResearchAgent, question)`. Pass text or a sequence of
native LangChain messages. The result is the native state dictionary.
It includes messages and, when configured, a structured response.
LangGraph can also return interrupt data. Read the model's message
content when you need display text.

`ResearchAgent.stream(question)` yields native state snapshots in values
mode. Use `await ResearchAgent.native()` or
`await Agent.native(ResearchAgent)` for native stream modes and graph
operations.

Open an application scope within each concurrent workflow node that
calls an agent. The node can return the agent result as native graph
state. Each agent invocation records timing and status. The logs
omit prompts, private tool values, and exception details.

See [configuration](/framework/ai/agents/configuration/) and
[tools](/framework/ai/agents/tools/).
