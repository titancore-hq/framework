"""Define application-owned authentication service contracts.

Identity models and credential lookup remain application responsibilities.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class AuthenticationService[CredentialsT, PrincipalT](Protocol):
    """Describe credential exchange and current-scope identity resolution.

    Implementations must validate signed bearer tokens before returning users.
    """

    async def attempt(self, credentials: CredentialsT) -> str | None:
        """Verify credentials and return a signed bearer token when valid.

        Args:
            credentials: Application-defined credential data.

        Returns:
            An expiring bearer token, or ``None`` for invalid credentials.
        """
        ...

    async def user(self) -> PrincipalT | None:
        """Resolve the authenticated principal in the active scope.

        Returns:
            The authorized principal, or ``None`` when unauthenticated.
        """
        ...

    async def check(self) -> bool:
        """Report whether the current scope has an authenticated principal.

        Returns:
            ``True`` when identity validation succeeded.
        """
        ...


__all__ = ["AuthenticationService"]
