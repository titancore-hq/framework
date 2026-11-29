"""Expose typed resolution from the active application scope.

Dishka performs the underlying resolution.
"""

from titanspan.container.injection import current_scope


class App:
    """Resolve application services from the context-local native scope.

    Request and execution scopes take precedence through context binding.
    """

    @staticmethod
    async def make[T](dependency: type[T]) -> T:
        """Resolve a typed service in the active scope.

        Args:
            dependency: Registered dependency type.

        Returns:
            The resolved service.
        """
        return await current_scope().make(dependency)


__all__ = ["App"]
