"""Authenticate bearer credentials at the HTTP route boundary.

Authenticated identity is restored when the route completes or fails.
"""

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from titanspan.auth.exceptions import AuthenticationError
from titanspan.facades.auth import Auth
from titanspan.http.request import Request as HttpRequest


class Authenticate:
    """Require a valid JWT bearer token for a route.

    Missing and invalid credentials receive the same public response.
    """

    async def __call__(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Select the authenticated account for the downstream handler.

        Args:
            request: Active HTTP request.
            call_next: Remaining route middleware and handler.

        Returns:
            Handler response or an unauthenticated JSON response.
        """
        try:
            token = _bearer_token(request)
            guard = await Auth.guard()
            user = await guard.authenticate(token)
        except AuthenticationError:
            return JSONResponse(
                {"detail": "Unauthenticated."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        previous = getattr(request.state, "user", None)
        with guard.using(user):
            request.state.user = user
            try:
                return await call_next(request)
            finally:
                request.state.user = previous


def _bearer_token(request: Request) -> str:
    """Extract one bearer credential from the Authorization header.

    Args:
        request: Active HTTP request.

    Returns:
        Nonempty bearer credential.

    Raises:
        AuthenticationError: If the header is missing or malformed.
    """
    token = HttpRequest(request).bearer_token()
    if token is None:
        raise AuthenticationError
    return token


__all__ = ["Authenticate"]
