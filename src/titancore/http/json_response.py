"""Delegate JSON serialization through one native response instance.

The framework response base supplies its fluent header API.
"""

from collections.abc import Mapping

from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse as BaseJSONResponse

from titancore.http.response_headers import ResponseHeaders


class JsonResponse(ResponseHeaders, BaseJSONResponse):
    """Render JSON while retaining the framework response interface.

    FastAPI converts supported data and Starlette owns JSON serialization.
    """

    def __init__(
        self,
        data: object,
        status: int = 200,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        """Create the delegated JSON response.

        Args:
            data: JSON-compatible data or a host-supported model.
            status: HTTP status code.
            headers: Additional response headers.
        """
        BaseJSONResponse.__init__(
            self, jsonable_encoder(data), status_code=status, headers=headers
        )


__all__ = ["JsonResponse"]
