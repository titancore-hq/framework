# AI memory instructions

Conversation continuity currently uses an agent's explicit thread identifier
and the shared Redis checkpointer. Do not duplicate checkpoint serialization
or create a second memory registry. Application session ownership, listings,
and retained business records belong in application models and policies.

Cross-conversation retrieval memory is not currently implemented.
