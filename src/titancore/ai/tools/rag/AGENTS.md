# Retrieval tool instructions

Retrieval adapters belong here when implemented. Compose application tools
with the existing PostgreSQL/pgvector database and filesystem services.
Delegate embedding and retrieval mechanics to established libraries. Keep
source schemas, role filters, and citation policies application-owned.

The native BM25 adapter and reciprocal-rank fusion helper are implemented. It accepts an
application identity callback; it must not infer access or source schemas.
