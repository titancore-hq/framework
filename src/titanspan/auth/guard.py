"""Authenticate API accounts through signed bearer tokens.

Request identity is scoped with context variables and restored on exit.
"""

from asyncio import to_thread
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

from titanspan.auth.exceptions import AuthenticationError
from titanspan.auth.jwt import JWT
from titanspan.contracts.auth.authenticatable import Authenticatable
from titanspan.contracts.auth.guard import Guard as GuardContract
from titanspan.contracts.auth.user_provider import UserProvider
from titanspan.contracts.hashing import HashManager


class JWTGuard(GuardContract):
    """Compose token validation, account lookup, and password verification.

    The application user provider owns account eligibility.
    """

    def __init__(
        self, tokens: JWT, users: UserProvider, hashing: HashManager
    ) -> None:
        """Retain application-owned authentication services.

        Args:
            tokens: Configured access token service.
            users: Application account provider.
            hashing: Password hashing manager.
        """
        self._tokens = tokens
        self._users = users
        self._hashing = hashing
        self._dummy_hash: str | None = None
        self._user: ContextVar[Authenticatable | None] = ContextVar(
            "titanspan_authenticated_user", default=None
        )

    async def attempt(self, credentials: Mapping[str, object]) -> str | None:
        """Verify credentials and issue an access token on success.

        Args:
            credentials: Login fields including a plain password.

        Returns:
            Access token or None for invalid credentials.
        """
        password = credentials.get("password")
        if not isinstance(password, str):
            return None
        fields = {
            key: value
            for key, value in credentials.items()
            if key != "password"
        }
        dummy_hash = self._dummy_hash
        if dummy_hash is None:
            # Use the same configured work factor for absent account checks.
            dummy_hash = await self._hashing.make("dummy-password")
            self._dummy_hash = dummy_hash
        user = await self._users.retrieve_by_credentials(fields)
        encoded = dummy_hash if user is None else user.get_auth_password()
        valid = await self._hashing.check(password, encoded)
        if user is None or not valid:
            return None
        return await to_thread(self.login, user)

    def login(self, user: Authenticatable) -> str:
        """Issue a token for an account already verified by the application.

        Args:
            user: Account whose authentication the caller has established.

        Returns:
            Signed access token.
        """
        return self._tokens.issue(user.get_auth_identifier())

    async def authenticate(self, token: str) -> Authenticatable:
        """Validate an access token and reload its eligible account.

        Args:
            token: Encoded bearer token.

        Returns:
            Eligible account.

        Raises:
            AuthenticationError: If the token or account is invalid.
        """
        claims = await to_thread(self._tokens.decode, token)
        user = await self._users.retrieve_by_id(str(claims["sub"]))
        if user is None:
            raise AuthenticationError
        return user

    def user(self) -> Authenticatable | None:
        """Return the account selected for this execution context.

        Outside an authenticated request the result is None.
        """
        return self._user.get()

    def id(self) -> str | None:
        """Return the current account identifier.

        Guests have no identifier.
        """
        user = self.user()
        return None if user is None else user.get_auth_identifier()

    def check(self) -> bool:
        """Determine whether this context has an authenticated account.

        Merely issuing or decoding a token does not select an account.
        """
        return self.user() is not None

    @contextmanager
    def using(self, user: Authenticatable) -> Generator[None]:
        """Select one authenticated account for an execution scope.

        Args:
            user: Account to expose within the scope.

        Yields:
            Control to the authenticated operation.
        """
        token = self._user.set(user)
        try:
            yield
        finally:
            self._user.reset(token)


__all__ = ["JWTGuard"]
