---
title: Retrieval and MCP
---

Register `RetrievalProvider` from `titanspan.tools` with the name of a
table installed by the application. Install the PostgreSQL vector extension
and prepare the table through migrations. Inject `PGVectorStore` to add
documents and search them with the configured embeddings. Use native
document loaders and text splitters.

Register `MCPProvider` with trusted server connection settings. Inject
`MultiServerMCPClient` to discover and invoke native tools. Keep server
commands and URLs in application configuration.

Run `make ai-smoke` for a local example. It exercises checkpoint resumption,
cache isolation, semantic retrieval, a local MCP tool, and a Taskiq worker
without a paid model API.
