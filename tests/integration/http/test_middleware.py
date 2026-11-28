"""Exercise native HTTP middleware through a real in-process ASGI server.

The integration uses real components and local test services.
"""

from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient
from starlette.middleware import Middleware

from titanspan.contracts.container import ServiceRegistry
from titanspan.contracts.foundation import ServiceProvider
from titanspan.contracts.http import HttpRequest, HttpResponse, RequestHandler
from titanspan.foundation import Application, ApplicationBuilder
from titanspan.http import (
    CorsMiddleware,
    HttpsRedirectMiddleware,
    Response,
    TrustedHostMiddleware,
)

pytestmark = pytest.mark.integration


class TraceRecorder:
    """Collect middleware order and request metadata for one test app.

    The integration uses real components and local test services.
    """

    def __init__(self) -> None:
        """Initialize an isolated ordered trace.

        The integration uses real components and local test services.
        """
        self.events: list[str] = []

    events: list[str]


class TraceProvider(ServiceProvider):
    """Register the test trace before the application composes its graph.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Retain the isolated test trace for provider registration.

        The integration uses real components and local test services.
        """
        self._trace = trace

    def register(self, container: ServiceRegistry) -> None:
        """Bind the trace instance before graph composition begins.

        The integration uses real components and local test services.
        """
        container.instance(TraceRecorder, self._trace)

    _trace: TraceRecorder


class FirstMiddleware:
    """Record outer execution and add a header after downstream handling.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Receive the application-owned trace service.

        The integration uses real components and local test services.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Wrap the next response while observing the active request.

        The integration uses real components and local test services.
        """
        self._trace.events.append(f"first:{request.path}")
        response = await next_handler(request)
        response.with_header("X-First", "complete")
        return response

    _trace: TraceRecorder


class SecondMiddleware:
    """Record the inner middleware before and after route execution.

    The integration uses real components and local test services.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Receive the same application-owned trace service.

        The integration uses real components and local test services.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Record ordered execution around the downstream route.

        The integration uses real components and local test services.
        """
        self._trace.events.append("second:before")
        response = await next_handler(request)
        self._trace.events.append("second:after")
        return response

    _trace: TraceRecorder


class ThirdMiddleware:
    """Record the outermost position in a builder-configured stack.

    The marker lets the integration test observe bootstrap ordering.
    """

    def __init__(self, trace: TraceRecorder) -> None:
        """Retain this application's trace service.

        Args:
            trace: Application-owned middleware execution trace.
        """
        self._trace = trace

    async def handle(
        self,
        request: HttpRequest,
        next_handler: RequestHandler,
    ) -> HttpResponse:
        """Record entry before passing control to downstream middleware.

        Args:
            request: Current native request.
            next_handler: Remaining middleware and endpoint handler.

        Returns:
            The downstream response.
        """
        self._trace.events.append(f"third:{request.path}")
        return await next_handler(request)

    _trace: TraceRecorder


def test_native_middleware_is_ordered_injected_and_can_transform_response() -> (
    None
):
    """Inject middleware from the native container around a real route.

    The integration uses real components and local test services.
    """
    trace = TraceRecorder()
    application = Application(
        config={"app": {"name": "middleware test"}},
        service_providers=(TraceProvider(trace),),
        http_middleware=(FirstMiddleware, SecondMiddleware),
    )

    async def endpoint() -> Response:
        """Return one native response through the ASGI test client.

        The integration uses real components and local test services.
        """
        return Response("ok")

    application.asgi.add_api_route("/middleware", endpoint)

    with TestClient(application.asgi) as client:
        result = client.get("/middleware")

    assert result.status_code == HTTPStatus.OK
    assert result.text == "ok"
    assert result.headers["x-first"] == "complete"
    assert trace.events == [
        "first:/middleware",
        "second:before",
        "second:after",
    ]


def test_application_builder_configures_an_isolated_global_stack() -> None:
    """Apply middleware stack edits before each application is built.

    Existing applications retain their immutable stack after builder edits.
    """
    trace = TraceRecorder()
    builder = Application.builder().with_service_provider(
        TraceProvider(trace),
    )
    builder.with_http_middleware(FirstMiddleware, SecondMiddleware)
    builder.prepend_http_middleware(ThirdMiddleware)
    builder.replace_http_middleware(FirstMiddleware, SecondMiddleware)
    first_application = builder.build()
    builder.remove_http_middleware(SecondMiddleware)
    second_application = builder.build()

    async def endpoint() -> Response:
        """Return a native response through either built application.

        Returns:
            A short response proving the selected middleware stack ran.
        """
        return Response("ok")

    first_application.asgi.add_api_route("/first", endpoint)
    second_application.asgi.add_api_route("/second", endpoint)
    with TestClient(first_application.asgi) as client:
        assert client.get("/first").text == "ok"
    assert trace.events == [
        "third:/first",
        "second:before",
        "second:before",
        "second:after",
        "second:after",
    ]
    trace.events.clear()
    with TestClient(second_application.asgi) as client:
        assert client.get("/second").text == "ok"
    assert trace.events == ["third:/second"]


def test_application_builder_inserts_global_middleware_around_reference() -> (
    None
):
    """Insert middleware before and after one registered global class.

    Real requests observe declared order and preserve intentional duplicates.
    """
    with pytest.raises(ValueError, match="reference"):
        Application.builder().insert_http_middleware_before(
            FirstMiddleware,
            ThirdMiddleware,
        )

    trace = TraceRecorder()
    application = (
        Application.builder()
        .with_service_provider(TraceProvider(trace))
        .with_http_middleware(FirstMiddleware, SecondMiddleware)
        .insert_http_middleware_before(
            SecondMiddleware,
            ThirdMiddleware,
        )
        .insert_http_middleware_after(
            FirstMiddleware,
            ThirdMiddleware,
        )
        .build()
    )
    application.asgi.add_api_route("/inserted", lambda: {"ok": True})

    with TestClient(application.asgi) as client:
        response = client.get("/inserted")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"ok": True}
    assert trace.events == [
        "first:/inserted",
        "third:/inserted",
        "third:/inserted",
        "second:before",
        "second:after",
    ]


def test_cors_and_trusted_host_middleware_use_starlette_policy() -> None:
    """Handle CORS preflight and reject untrusted Host values.

    These ASGI middleware adapters delegate protocol behavior to Starlette.
    """
    application = (
        ApplicationBuilder(Application)
        .with_asgi_middleware(
            Middleware(
                CorsMiddleware,
                allow_origins=["https://client.test"],
                allow_methods=["GET"],
            ),
        )
        .with_asgi_middleware(
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=["testserver"],
            ),
        )
        .build()
    )

    async def endpoint() -> Response:
        """Return a response for security middleware integration checks.

        The test only inspects behavior added by the outer middleware.
        """
        return Response("ok")

    application.router.get("/security", endpoint)
    with TestClient(application.asgi) as client:
        preflight = client.options(
            "/security",
            headers={
                "Origin": "https://client.test",
                "Access-Control-Request-Method": "GET",
            },
        )
        rejected = client.get(
            "/security",
            headers={"Host": "untrusted.test"},
        )

    assert preflight.status_code == HTTPStatus.OK
    assert preflight.headers["access-control-allow-origin"] == (
        "https://client.test"
    )
    assert rejected.status_code == HTTPStatus.BAD_REQUEST


def test_https_redirect_middleware_uses_secure_scheme() -> None:
    """Redirect plain HTTP before dispatching the application route.

    The ASGI route remains reachable after the client uses HTTPS.
    """
    application = (
        ApplicationBuilder(Application)
        .with_asgi_middleware(Middleware(HttpsRedirectMiddleware))
        .build()
    )

    async def endpoint() -> Response:
        """Return a response that should not run over plain HTTP.

        The middleware redirects before this endpoint can execute.
        """
        return Response("secure")

    application.router.get("/secure", endpoint)
    with TestClient(application.asgi) as client:
        result = client.get("/secure", follow_redirects=False)

    assert result.status_code == HTTPStatus.TEMPORARY_REDIRECT
    assert result.headers["location"] == "https://testserver/secure"
