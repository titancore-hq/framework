"""Resolve application classes through the existing container boundary.

Pipeline stages and AI tools share the same constructor-resolution rules.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from titancore.contracts.container import Container


def resolve_instance(value: object, container: Container | None) -> object:
    """Construct a class or retain an existing application object.

    Args:
        value: Class or already constructed object.
        container: Optional application dependency resolver.

    Returns:
        An object ready for application invocation.
    """
    if not inspect.isclass(value):
        return value
    if container is None:
        return value()
    return (
        container.make(value)
        if container.bound(value)
        else container.call(value)
    )


async def resolve_instance_async(
    value: object, container: Container | None
) -> object:
    """Resolve registered async resources before constructing a class.

    Args:
        value: Class or already constructed object.
        container: Optional application dependency resolver.

    Returns:
        An object ready for application invocation.
    """
    if (
        inspect.isclass(value)
        and container is not None
        and container.bound(value)
    ):
        return await container.get(value)
    return resolve_instance(value, container)


__all__ = ["resolve_instance", "resolve_instance_async"]
