"""Authenticate application accounts with pwdlib and expiring PyJWT tokens.

The application supplies the account and subject lookup policies.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import jwt
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from titanspan.hashing import PasswordHasher

_ALGORITHM = "HS256"


class AuthSettings(BaseSettings):
    """Require signing configuration for this bearer-token application.

    Applications supply a random signing key of at least 32 bytes.
    """

    model_config = SettingsConfigDict(env_prefix="AUTH_")
    signing_key: SecretStr = Field(min_length=32)
    issuer: str = Field(min_length=1)
    audience: str = Field(min_length=1)
    token_lifetime: int = Field(default=900, gt=0, le=3600)


class Credentials(BaseModel):
    """Validate an application's login input.

    Pydantic redacts the password in its representation.
    """

    username: str = Field(min_length=1, max_length=256)
    password: SecretStr = Field(min_length=1, max_length=1024)


@dataclass(frozen=True, slots=True)
class Principal:
    """Identify an application account.

    Authorization stays with the application that resolves this identity.
    """

    identifier: str


@dataclass(frozen=True, slots=True)
class LoginRecord:
    """Supply an account identity and its stored password hash.

    Return this record from an application-owned account lookup.
    """

    principal: Principal
    password_hash: str = field(repr=False)


type AccountLookup = Callable[[str], Awaitable[LoginRecord | None]]
type SubjectLookup = Callable[[str], Awaitable[Principal | None]]


class Authentication:
    """Verify credentials and bearer identity with native libraries.

    Look up the subject on each protected request.
    """

    def __init__(
        self,
        settings: AuthSettings,
        accounts: AccountLookup,
        subjects: SubjectLookup,
        hasher: PasswordHasher,
        dummy_hash: str,
    ) -> None:
        """Retain the application settings and lookup callbacks.

        The dummy hash gives missing accounts the same hashing path.
        """
        self._settings = settings
        self._accounts = accounts
        self._subjects = subjects
        self._hasher = hasher
        self._dummy_hash = dummy_hash

    async def attempt(self, credentials: Credentials) -> str | None:
        """Verify a credential pair and issue a short-lived token.

        Failed authentication returns None.
        """
        record = await self._accounts(credentials.username)
        hashed = (
            record.password_hash if record is not None else self._dummy_hash
        )
        valid = await self._hasher.check(
            credentials.password.get_secret_value(),
            hashed,
        )
        if record is None or not valid or not record.principal.identifier:
            return None
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": record.principal.identifier,
                "iss": self._settings.issuer,
                "aud": self._settings.audience,
                "iat": now,
                "exp": now + timedelta(seconds=self._settings.token_lifetime),
            },
            self._settings.signing_key.get_secret_value(),
            algorithm=_ALGORITHM,
        )

    async def resolve(self, token: str) -> Principal | None:
        """Validate required claims and resolve the live subject.

        PyJWT verifies the fixed algorithm, signature, and expiration.
        """
        try:
            claims = jwt.decode(
                token,
                self._settings.signing_key.get_secret_value(),
                algorithms=[_ALGORITHM],
                issuer=self._settings.issuer,
                audience=self._settings.audience,
                options={"require": ["sub", "iss", "aud", "iat", "exp"]},
            )
        except jwt.InvalidTokenError:
            return None
        subject: object = claims["sub"]
        if not isinstance(subject, str) or not subject:
            return None
        principal = await self._subjects(subject)
        if principal is None or principal.identifier != subject:
            return None
        return principal
