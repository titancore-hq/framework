"""Provide the integration resource through the native provider API.

The provider demonstrates application-scoped cleanup behavior.
"""

from collections.abc import Iterator

from tests.integration.foundation.managed_resource import ManagedResource

from titanspan.dependencies import Provider, Scope, provide


class ResourceProvider(Provider):
    """Provide one application-scoped resource for lifecycle checks.

    The provider delegates construction and cleanup to the native resolver.
    """

    @provide(scope=Scope.APP)
    def resource(self) -> Iterator[ManagedResource]:
        """Yield a resource and record native finalization.

        Returns:
            An application-scoped resource whose close state is observable.
        """
        resource = ManagedResource()
        try:
            yield resource
        finally:
            resource.closed = True


__all__ = ["ResourceProvider"]
