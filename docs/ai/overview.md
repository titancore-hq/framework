---
title: AI models and embeddings
---

The standard package includes its LangChain model and embedding dependencies.
Model resources remain lazy until an application requests them.

Register `ModelProvider` from `titanspan.ai` with two model factories.
Use settings to select native models and identifiers.

```python
from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings

from titanspan.ai import ModelProvider

models = ModelProvider(
    chat=lambda: init_chat_model("openai:gpt-4o-mini"),
    embeddings=lambda: init_embeddings("openai:text-embedding-3-small"),
)
```

Inject `BaseChatModel` or `Embeddings`. Use the model's native methods for
async invocation, streaming, tool calls, and structured output. Use the
LangChain fake models and deterministic embeddings for local tests.

See [persistent memory](memory.md) to store and search application data.
