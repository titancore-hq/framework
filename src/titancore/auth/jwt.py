"""Issue and validate access tokens through PyJWT.

Algorithm and claim requirements come from trusted application configuration.
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import jwt
from jwt.exceptions import InvalidTokenError

from titancore.auth.exceptions import AuthenticationError
from titancore.config import Repository

MIN_SECRET_BYTES = 32


class JWT:
    """Delegate signed access token mechanics to PyJWT.

    Issuer, audience, expiration, and subject are required on every token.
    """

    def __init__(self, configuration: Mapping[str, object]) -> None:
        """Read trusted token signing and validation settings.

        Args:
            configuration: Signing key, algorithm, issuer, audience, and TTL.
        """
        settings = Repository(configuration)
        self._algorithm = settings.string("algorithm", "HS256")
        if self._algorithm not in {"HS256", "RS256", "ES256"}:
            message = "Unsupported JWT algorithm."
            raise ValueError(message)
        self._key = settings.string("secret", "")
        self._public_key = (
            self._key
            if self._algorithm == "HS256"
            else settings.string("public_key", "")
        )
        if self._algorithm != "HS256" and not self._public_key:
            message = "Asymmetric JWT algorithms require a public key."
            raise ValueError(message)
        self._issuer = settings.string("issuer", "titancore")
        self._audience = settings.string("audience", "api")
        self._ttl = settings.integer("ttl", 3600)
        if (
            not self._key
            or not self._issuer
            or not self._audience
            or self._ttl <= 0
        ):
            message = "JWT requires a key, issuer, audience, and positive TTL."
            raise ValueError(message)
        if (
            self._algorithm == "HS256"
            and len(self._key.encode()) < MIN_SECRET_BYTES
        ):
            message = "HS256 signing keys require at least 32 bytes."
            raise ValueError(message)

    def issue(self, identifier: str) -> str:
        """Issue an expiring access token for one account.

        Args:
            identifier: Stable nonempty account identifier.

        Returns:
            Signed access token.
        """
        if not identifier:
            message = "JWT subjects must not be empty."
            raise ValueError(message)
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": identifier,
                "iss": self._issuer,
                "aud": self._audience,
                "iat": now,
                "nbf": now,
                "exp": now + timedelta(seconds=self._ttl),
                "jti": uuid4().hex,
            },
            self._key,
            algorithm=self._algorithm,
        )

    def decode(self, token: str) -> dict[str, object]:
        """Validate the signature and required claims.

        Args:
            token: Encoded bearer token.

        Returns:
            Verified token claims.

        Raises:
            AuthenticationError: If validation fails.
        """
        try:
            claims = cast(
                "dict[str, object]",
                jwt.decode(
                    token,
                    self._public_key,
                    algorithms=[self._algorithm],
                    issuer=self._issuer,
                    audience=self._audience,
                    options={
                        "require": [
                            "exp",
                            "iat",
                            "nbf",
                            "sub",
                            "iss",
                            "aud",
                            "jti",
                        ]
                    },
                ),
            )
            if not isinstance(claims["sub"], str) or not claims["sub"]:
                raise AuthenticationError
        except InvalidTokenError as error:
            raise AuthenticationError from error
        return claims


__all__ = ["JWT"]
