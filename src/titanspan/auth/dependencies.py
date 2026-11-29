"""Protect FastAPI routes with its native bearer dependency.

The resolved principal lives in the active Dishka request.
"""

from typing import Annotated

from fastapi import HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from titanspan.auth.service import Authentication, Principal
from titanspan.auth.service_provider import RequestIdentity
from titanspan.container.injection import current_scope

_bearer = HTTPBearer(auto_error=False)


async def require_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Security(_bearer)
    ],
) -> Principal:
    """Require a valid bearer token and bind its trusted identity.

    FastAPI includes the bearer scheme in OpenAPI.
    """
    scope = current_scope()
    principal = None
    if credentials is not None:
        auth = await scope.make(Authentication)
        principal = await auth.resolve(credentials.credentials)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    identity = await scope.make(RequestIdentity)
    identity.principal = principal
    return principal
