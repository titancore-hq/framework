"""Scope persistent thread identifiers without delimiter collisions.

Application authorization remains responsible for access to thread identifiers.
"""

import json
from hashlib import sha256

from langchain_core.runnables import RunnableConfig

from titancore.ai.exceptions import INVALID_THREAD_MESSAGE, AIError


def thread_config(kind: str, name: str, thread_id: str) -> RunnableConfig:
    """Build native checkpoint configuration for one application operation.

    Args:
        kind: Agent or workflow identity category.
        name: Stable application operation name.
        thread_id: Application-owned execution identifier.

    Returns:
        Native configuration with an unambiguous combined identity.
    """
    if not thread_id.strip():
        raise AIError(INVALID_THREAD_MESSAGE)
    # Opaque IDs avoid Redis TAG separators and preserve compound identity.
    identity = sha256(json.dumps([kind, name, thread_id]).encode()).hexdigest()
    return {"configurable": {"thread_id": identity}}


__all__: list[str] = []
