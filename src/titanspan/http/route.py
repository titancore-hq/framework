"""Keep framework injection on FastAPI's actual request object.

FastAPI retains body parsing, validation, and response serialization.
"""

from collections.abc import Callable, Coroutine

from fastapi.routing import APIRoute as BaseRoute
from starlette.requests import Request as BaseRequest
from starlette.responses import Response as BaseResponse

from titanspan.http.context import bind_request


class HttpRoute(BaseRoute):
    """Bind the native parser context for each framework route.

    Included routers retain this behavior when FastAPI rebuilds routes.
    """

    def get_route_handler(
        self,
    ) -> Callable[[BaseRequest], Coroutine[object, object, BaseResponse]]:
        """Return a context-bound native route handler.

        Returns:
            Handler sharing FastAPI's request body cache.
        """
        return bind_request(super().get_route_handler())


__all__: list[str] = []
