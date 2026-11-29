"""Resolve authentication through the active application.

The request scope owns the verified principal.
"""

from titanspan.auth.service import Authentication, Credentials, Principal
from titanspan.auth.service_provider import RequestIdentity
from titanspan.facades.app import App


class Auth:
    """Access credential verification and request identity.

    Protected routes install the native bearer dependency first.
    """

    @staticmethod
    async def attempt(credentials: Credentials) -> str | None:
        """Try to authenticate credentials.

        Return a signed token only on success.
        """
        return await (await App.make(Authentication)).attempt(credentials)

    @staticmethod
    async def user() -> Principal | None:
        """Return the principal from the active request.

        An unauthenticated request has no principal.
        """
        return (await App.make(RequestIdentity)).principal

    @staticmethod
    async def check() -> bool:
        """Report whether the current request is authenticated.

        Only verified bearer tokens bind an identity.
        """
        return await Auth.user() is not None
