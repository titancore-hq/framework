# Cache contract instructions

Keep cache contracts independent of Redis and other infrastructure clients.
Define only operations required by application memory and checkpoint callers.
Concrete Redis behavior belongs in `titancore.cache`.
