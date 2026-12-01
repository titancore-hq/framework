"""Require configured abilities at the HTTP route boundary.

Authentication middleware establishes the user before authorization.
"""

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from titanspan.authorization.exceptions import AuthorizationError
from titanspan.facades.gate import Gate


class Authorize:
    """Require one application ability and its configured arguments.

    Policies may also be invoked directly inside route handlers.
    """

    def __init__(self, ability: str, *arguments: object) -> None:
        """Retain the route authorization requirement.

        Args:
            ability: Required ability.
            *arguments: Fixed application values passed to the decision.
        """
        self._ability = ability
        self._arguments = arguments

    async def __call__(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Run the handler after an explicit authorization decision.

        Args:
            request: Active HTTP request.
            call_next: Remaining middleware and route handler.

        Returns:
            Handler response or a forbidden JSON response.
        """
        try:
            await Gate.authorize(self._ability, *self._arguments)
        except AuthorizationError:
            return JSONResponse(
                {"detail": "This action is unauthorized."}, status_code=403
            )
        return await call_next(request)


__all__ = ["Authorize"]
