---
title: Persistent memory
---

Register `MemoryProvider` from `titanspan.ai.memory` with the same
PostgreSQL URL used for the database. A native `postgresql` URL also
works. LangGraph opens its own Psycopg pool. Run `AsyncPostgresStore.setup()`
as part of database setup before serving requests.

For semantic search, pass a native index such as
`index={"dims": 1536, "embed": embedding_model, "fields": ["text"]}`.
Match the dimension to the configured embedding model. Search requires
an index. Key operations also work without an index.

Inject `Memory` from `titanspan.facades` with `FromDishka[Memory]`.
Select a namespace with an identity obtained from a trusted context.

```python
preferences = memory.namespace("users", str(authenticated_user.id))
await preferences.put("language", {"text": "Python"})
value = await preferences.get("language")
matches = await preferences.search("Preferred programming language")
await preferences.delete("language")
```

Use an application-owned category and identifier for user, agent, or
workflow memory. Derive the user identifier from authentication before
selecting the namespace. Keep client-supplied namespace values out of
authorization decisions. Use `memory.store` for native LangGraph access.

PostgreSQL persists memory. The application Redis cache stores temporary
results. Dedicated checkpoint Redis stores workflow state for resumption.
