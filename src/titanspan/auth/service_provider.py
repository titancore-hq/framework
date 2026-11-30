"""Register authentication and per-request identity with Dishka.

No token or identity is cached across requests.
"""

from secrets import token_urlsafe

from titanspan.auth.service import (
    AccountLookup,
    Authentication,
    AuthSettings,
    Principal,
    SubjectLookup,
)
from titanspan.container import Provider, Scope, provide
from titanspan.contracts.hashing import Hasher


class RequestIdentity:
    """Hold the verified identity for one request scope.

    A request begins without an authenticated identity.
    """

    def __init__(self) -> None:
        """Start with no verified principal.

        Only a successful bearer dependency sets the principal.
        """
        self.principal: Principal | None = None


class AuthProvider(Provider):
    """Compose credential and bearer authentication with app callbacks.

    The host supplies account lookup storage.
    """

    def __init__(
        self,
        settings: AuthSettings,
        accounts: AccountLookup,
        subjects: SubjectLookup,
    ) -> None:
        """Register secure settings and application account resolution.

        Accounts and subjects can use the request's database scope.
        """
        super().__init__()
        self._settings = settings
        self._accounts = accounts
        self._subjects = subjects

    @provide(scope=Scope.APP)
    async def authentication(self, hasher: Hasher) -> Authentication:
        """Create the native-backed authentication service lazily.

        Generate the dummy hash once per application.
        """
        return Authentication(
            self._settings,
            self._accounts,
            self._subjects,
            hasher,
            await hasher.make_async(token_urlsafe(32)),
        )

    @provide(scope=Scope.REQUEST)
    def identity(self) -> RequestIdentity:
        """Create an empty request identity.

        Dishka discards it with the request scope.
        """
        return RequestIdentity()
