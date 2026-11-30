"""Bind the active application and its current Dishka execution scope.

Foundation and Container use this single context for scoped facade access.
"""

from __future__ import annotations

from asyncio import Task, current_task
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from structlog.contextvars import bound_contextvars

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from dishka import AsyncContainer

    from titanspan.contracts.container import ServiceContainer
    from titanspan.contracts.http import ResponseFactory
    from titanspan.contracts.routing import UriUrlGenerator


class ApplicationContextError(RuntimeError):
    """Report resolution without a valid application execution context.

    Facades require an active application and a live execution scope.
    """


class ActiveScope:
    """Guard native Dishka resolution with one execution lifetime.

    Request and job scopes are owned by the task that opened them.
    """

    def __init__(
        self,
        native: AsyncContainer,
        *,
        container: ServiceContainer,
        application: object,
        task_bound: bool,
    ) -> None:
        """Record the resolver and the owner of this execution scope.

        Args:
            native: Native Dishka container for this scope.
            container: Canonical framework Container for the application.
            application: Application whose services this scope may resolve.
            task_bound: Restrict resolution to the opening task when true.
        """
        self._native = native
        self._container = container
        self._application = application
        self._owner: Task[object] | None = (
            current_task() if task_bound else None
        )
        self._open = True

    @property
    def native(self) -> AsyncContainer:
        """Return the live native resolver for its owning task.

        Returns:
            The Dishka container bound to this execution scope.

        Raises:
            ApplicationContextError: If the scope closed or another task uses
                this task-bound scope.
        """
        if not self._open or (
            self._owner is not None and self._owner is not current_task()
        ):
            message = "Resolution requires an active scope in this task."
            raise ApplicationContextError(message)
        return self._native

    @property
    def container(self) -> ServiceContainer:
        """Return the framework container that owns this scope.

        Returns:
            The canonical application Container.
        """
        return self._container

    @property
    def application(self) -> object:
        """Return the application that owns this scope.

        Returns:
            The active application identity.
        """
        return self._application

    async def make[T](self, dependency: type[T]) -> T:
        """Resolve a typed dependency through Dishka in this scope.

        Args:
            dependency: Registered service type.

        Returns:
            The native resolved service.
        """
        return await self.native.get(dependency)

    def invalidate(self) -> None:
        """Reject further access after native scope cleanup starts.

        Dishka remains responsible for finalizing services it created.
        """
        self._open = False


@dataclass(frozen=True, slots=True)
class ActiveApplicationContext:
    """Identify one application, its canonical container, and live scope.

    Attributes:
        application: Active application object owned by Foundation.
        container: The Dishka-backed framework container.
        scope: Current application, request, job, or workflow scope.
    """

    application: object
    container: ServiceContainer
    scope: ActiveScope
    uri_url_generator: Callable[[], UriUrlGenerator] | None = None
    response_factory: Callable[[], ResponseFactory] | None = None


_ACTIVE_CONTEXT: ContextVar[ActiveApplicationContext | None] = ContextVar(
    "titanspan_active_application_context",
    default=None,
)


@contextmanager
def bind_application_context(
    application: object,
    container: ServiceContainer,
    scope: ActiveScope,
    *,
    uri_url_generator: Callable[[], UriUrlGenerator] | None = None,
    response_factory: Callable[[], ResponseFactory] | None = None,
) -> Generator[ActiveApplicationContext]:
    """Bind one application and scope until normal or exceptional exit.

    Args:
        application: Application that owns the selected Container.
        container: Canonical Dishka-backed application container.
        scope: Live execution scope owned by that container.
        uri_url_generator: Optional application-owned URL generator resolver.
        response_factory: Optional application-owned response factory resolver.

    Yields:
        The context visible to facades during this execution.

    Raises:
        ApplicationContextError: If the scope belongs to another container.

    Notes:
        ContextVar tokens isolate concurrent tasks and restore nested scopes.
    """
    if scope.container is not container or scope.application is not application:
        message = "Application context scope must belong to its container."
        raise ApplicationContextError(message)
    active = ActiveApplicationContext(
        application,
        container,
        scope,
        uri_url_generator,
        response_factory,
    )
    token: Token[ActiveApplicationContext | None] = _ACTIVE_CONTEXT.set(active)
    try:
        yield active
    finally:
        _ACTIVE_CONTEXT.reset(token)


@contextmanager
def activate(scope: ActiveScope) -> Generator[ActiveApplicationContext]:
    """Bind the owner application and container recorded by one scope.

    Args:
        scope: Live scope whose lifecycle is managed by its caller.

    Yields:
        The active application context.
    """
    previous = active_application_context()
    if (
        previous is not None
        and previous.application is scope.application
        and previous.container is scope.container
    ):
        uri_url_generator = previous.uri_url_generator
        response_factory = previous.response_factory
    else:
        uri_url_generator = None
        response_factory = None
    with (
        bound_contextvars(execution_id=uuid4().hex),
        bind_application_context(
            scope.application,
            scope.container,
            scope,
            uri_url_generator=uri_url_generator,
            response_factory=response_factory,
        ) as active,
    ):
        yield active


def active_application_context() -> ActiveApplicationContext | None:
    """Return the context bound to the current task or thread.

    Returns:
        The active application context, or ``None`` outside application work.
    """
    return _ACTIVE_CONTEXT.get()


def current_scope() -> ActiveScope:
    """Return the live scope bound to the current application context.

    Returns:
        The active Dishka execution scope.

    Raises:
        ApplicationContextError: If no application or live scope is bound.
    """
    active = active_application_context()
    if active is None:
        message = "Resolution requires an active application or scope."
        raise ApplicationContextError(message)
    _ = active.scope.native
    return active.scope


__all__ = [
    "ActiveApplicationContext",
    "ActiveScope",
    "ApplicationContextError",
    "activate",
    "active_application_context",
    "bind_application_context",
    "current_scope",
]
