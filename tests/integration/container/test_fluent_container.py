"""Exercise fluent service registration with native Dishka resolution.

Each scope must retain the lifecycle selected by its registration.
"""

from asyncio import create_task, gather, sleep
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from fastapi import WebSocket
from fastapi.testclient import TestClient
from httpx2 import ASGITransport, AsyncClient

from titanspan._application_context import (
    active_application_context,
    current_scope,
)
from titanspan.container import (
    Container,
    Inject,
    Provider,
    Scope,
    inject,
    provide,
)
from titanspan.facades import App
from titanspan.foundation import Application, ServiceProvider

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class Repository:
    """Represent the repository contract.

    Tests bind an implementation to this type.
    """


class PostgresRepository(Repository):
    """Represent an application repository implementation.

    No database access is needed to verify constructor resolution.
    """


class Service:
    """Consume the selected repository through constructor injection.

    Dishka supplies the constructor argument.
    """

    def __init__(self, repository: Repository) -> None:
        """Store the injected repository.

        Args:
            repository: The configured implementation.
        """
        self.repository = repository


class RequestService:
    """Represent a request-scoped service.

    Its identity is isolated by Dishka.
    """

    def __init__(self) -> None:
        """Create a stable identifier for the request scope.

        Tests compare identifiers across concurrent requests.
        """
        self.identity = uuid4().hex


class Report:
    """Represent the result of a typed factory.

    The factory resolves its application dependency through Dishka.
    """

    def __init__(self, service: Service) -> None:
        """Retain a dependency supplied by the factory.

        Args:
            service: Application-scoped dependency.
        """
        self.service = service


def make_report(service: Service) -> Report:
    """Build a report through a typed function.

    Args:
        service: Resolved singleton.

    Returns:
        Report containing the singleton.
    """
    return Report(service)


class Setup(ServiceProvider):
    """Register a service and verify it is available during boot.

    The boot hook resolves through the current application context.
    """

    def register(self) -> None:
        """Declare application dependencies before graph compilation.

        The application supplies the repository separately.
        """
        self.app.singleton(Service)

    async def boot(self) -> None:
        """Resolve the completed service graph.

        The application facade is active while providers boot.
        """
        assert await App.make(Service) is await self.app.make(Service)


async def test_fluent_registration_and_isolated_scopes() -> None:
    """Resolve factories, class bindings, aliases, and instances.

    Verify singleton and request identities through the public API.
    """
    container = Container()
    label = "test"
    assert (
        container.bind(Repository, PostgresRepository)
        .singleton(Service)
        .scoped(RequestService)
        .bind(make_report)
        .instance(str, label)
        .alias(Service, object)
    ) is container

    async def resolve() -> RequestService:
        """Resolve one request service in its own execution scope.

        A second lookup inside that scope returns the same instance.
        """
        async with container.scope() as scope:
            request = await scope.make(RequestService)
            assert await App.make(RequestService) is request
            with pytest.raises(RuntimeError, match="scope in this task"):
                await create_task(App.make(RequestService))
        with pytest.raises(RuntimeError, match="active scope"):
            await scope.make(RequestService)
        return request

    async with container:
        service = await container.make(Service)
        assert isinstance(service.repository, PostgresRepository)
        assert await container.make(Service) is service
        assert await container.make(object) is service
        assert await container.make(str) is label
        assert await container.make(Repository) is not service.repository
        report = await container.make(Report)
        assert report.service is service
        assert await container.make(Report) is not report
        with pytest.raises(RuntimeError, match="startup"):
            await container.startup()
        left, right = await gather(resolve(), resolve())
        assert left is not right
        with pytest.raises(RuntimeError, match="registration"):
            container.singleton(Service)

    with pytest.raises(RuntimeError, match="active"):
        await App.make(Service)


async def test_application_provider_and_http_scope() -> None:
    """Use the same native scope for FastAPI injection and the App facade.

    The application provider registers and boots before the first request.
    """
    app = Application(providers=(Setup,))
    assert (
        app.bind(Repository, PostgresRepository).scoped(RequestService) is app
    )

    @app.asgi.get("/")
    @inject
    async def index(service: Inject[RequestService]) -> dict[str, str]:
        """Resolve an injected dependency from the request context.

        Returns:
            The scoped request identifier.
        """
        context = active_application_context()
        assert context is not None
        assert context.application is app
        assert context.container is app
        assert context.scope is current_scope()
        await sleep(0)
        assert await App.make(RequestService) is service
        return {"identity": service.identity}

    async with app:
        assert await App.make(Service) is await app.make(Service)
        async with AsyncClient(
            transport=ASGITransport(app=app.asgi),
            base_url="http://test",
        ) as client:
            left, right = await gather(client.get("/"), client.get("/"))
        left.raise_for_status()
        right.raise_for_status()
        assert left.json()["identity"] != right.json()["identity"]


class ManagedResource:
    """Record finalization performed by the native Dishka provider.

    The flag is set by the provider generator's finally block.
    """

    def __init__(self) -> None:
        """Start with an open resource.

        Dishka closes the resource when its application ends.
        """
        self.closed = False


class NativeProvider(Provider):
    """Provide a native generator alongside fluent registrations.

    The application delegates resource ownership to Dishka.
    """

    @provide(scope=Scope.APP)
    async def resource(self) -> AsyncIterator[ManagedResource]:
        """Yield a service and finalize it on scope exit.

        Yields:
            The application-owned resource.
        """
        resource = ManagedResource()
        try:
            yield resource
        finally:
            resource.closed = True


class FailingBoot(ServiceProvider):
    """Fail startup after initializing a native resource.

    The application must close the graph before reporting the failure.
    """

    async def boot(self) -> None:
        """Resolve a resource before raising a deliberate startup error.

        Raises:
            ValueError: The intentional startup failure.
        """
        self.resource = await App.make(ManagedResource)
        message = "boot failed"
        raise ValueError(message)


async def test_boot_failure_releases_native_graph() -> None:
    """Close initialized resources when a framework provider fails.

    Record the resolved resource through an application-owned provider.
    """
    instances: list[FailingBoot] = []

    class Capture(FailingBoot):
        """Keep a reference to the provider that initializes a resource.

        The test inspects its resource after the failure.
        """

        def register(self) -> None:
            """Record this provider before validation and boot.

            The native graph still owns the resolved resource.
            """
            instances.append(self)

    app = Application(providers=(Capture, NativeProvider()))
    with pytest.raises(ValueError, match="boot failed"):
        await app.startup()
    assert active_application_context() is None
    assert instances[0].resource.closed
    with pytest.raises(RuntimeError, match="active"):
        await App.make(ManagedResource)


async def test_concurrent_applications_have_independent_contexts() -> None:
    """Resolve and close separate native provider resources concurrently.

    A scope copied to a child task expires when the owning app closes.
    """

    async def use_application() -> ManagedResource:
        """Open one application and return its closed native service.

        Yields control while the other application's context is active.
        """
        app = Application(providers=(ServiceProvider, NativeProvider()))
        async with app:
            service = await App.make(ManagedResource)
            await sleep(0)
            assert await app.make(ManagedResource) is service
            assert await App.make(ManagedResource) is service

            async def after_close() -> None:
                """Reject stale context after the parent closes its container.

                The inherited context retains its original lifetime.
                """
                await sleep(0)
                with pytest.raises(RuntimeError, match="active scope"):
                    await App.make(ManagedResource)

            pending = create_task(after_close())
        await pending
        return service

    left, right = await gather(use_application(), use_application())
    assert left is not right
    assert left.closed
    assert right.closed


def test_websocket_resolution_through_asgi_lifespan() -> None:
    """Start the application via ASGI and resolve native socket context.

    The facade follows the same scope as the native injection decorator.
    """
    app = Application()
    app.singleton(Repository).singleton(Service)

    @app.asgi.websocket("/socket")
    @inject
    async def socket_endpoint(
        socket: WebSocket,
        service: Inject[Service],
        native_socket: Inject[WebSocket],
    ) -> None:
        """Send verification from the native session scope.

        Args:
            socket: WebSocket supplied by FastAPI.
            service: Service resolved by the native injection decorator.
            native_socket: WebSocket supplied by Dishka's native context.
        """
        assert socket.scope is native_socket.scope
        await socket.accept()
        await socket.send_json({"same": await App.make(Service) is service})
        await socket.close()

    with (
        TestClient(app.asgi) as client,
        client.websocket_connect(
            "/socket",
        ) as socket,
    ):
        assert socket.receive_json() == {"same": True}
