"""Type application authorization callbacks.

Both synchronous and asynchronous abilities are supported.
"""

from collections.abc import Awaitable, Callable

type Ability = Callable[..., bool | Awaitable[bool]]

__all__ = ["Ability"]
