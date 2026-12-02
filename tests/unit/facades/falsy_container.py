"""Provide a valid container with a false truth value.

Facade ownership depends on explicit selection rather than truthiness.
"""

from titancore.container import Container


class FalsyContainer(Container):
    """Represent a custom application container with no truth value.

    Its registrations retain ordinary framework container behavior.
    """

    def __bool__(self) -> bool:
        """Return false regardless of registered services.

        Returns:
            False to exercise explicit ownership selection.
        """
        return False


__all__ = ["FalsyContainer"]
