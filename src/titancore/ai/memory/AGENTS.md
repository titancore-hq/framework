# AI memory instructions

Conversation continuity currently uses an agent's explicit thread identifier
and the shared Redis checkpointer. Do not duplicate checkpoint serialization
or create a second memory registry. Application session ownership, listings,
and retained business records belong in application models and policies.

Cross-conversation retrieval memory is not currently implemented.

Public conversation history exposes only user and assistant text through the
Conversation and Message contracts. Forgetting a conversation deletes its
native checkpoint history. Keep the facade as a thin manager proxy.
