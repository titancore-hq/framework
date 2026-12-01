"""Verify signed access tokens and claim enforcement.

PyJWT owns token parsing, signatures, and registered claim validation.
"""

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from titanspan.auth.exceptions import AuthenticationError
from titanspan.auth.jwt import JWT

pytestmark = pytest.mark.unit
KEY = "a" * 32


def test_signed_token_round_trip() -> None:
    """Issue unique tokens and validate their subject.

    A different signing key cannot validate the token.
    """
    tokens = JWT({"secret": KEY})
    first = tokens.issue("42")
    assert tokens.decode(first)["sub"] == "42"
    assert tokens.issue("42") != first
    with pytest.raises(AuthenticationError, match="Unauthenticated"):
        JWT({"secret": "b" * 32}).decode(first)
    with pytest.raises(AuthenticationError):
        tokens.decode("not-a-token")
    with pytest.raises(ValueError, match="must not be empty"):
        tokens.issue("")


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"secret": "short"},  # pragma: allowlist secret
        {"secret": KEY, "algorithm": "none"},
        {"secret": KEY, "ttl": 0},
        {"secret": KEY, "issuer": ""},
        {"secret": KEY, "audience": ""},
    ],
)
def test_invalid_jwt_configuration(values: dict[str, object]) -> None:
    """Reject configuration that cannot enforce access token boundaries.

    Unsafe settings fail before token issuance.
    """
    with pytest.raises(ValueError, match=r"JWT|HS256"):
        JWT(values)


@pytest.mark.parametrize(
    ("claim", "value"),
    [
        ("exp", 0),
        ("nbf", 99999999999),
        ("iat", 99999999999),
        ("iss", "other-issuer"),
        ("aud", "other-audience"),
        ("sub", ""),
        ("sub", 123),
        ("jti", 123),
    ],
)
def test_invalid_registered_claims(claim: str, value: object) -> None:
    """Reject valid signatures carrying unacceptable registered claims.

    Token authenticity alone does not establish an account.
    """
    tokens = JWT({"secret": KEY})
    claims = tokens.decode(tokens.issue("42"))
    claims[claim] = value
    encoded = jwt.encode(claims, KEY, algorithm="HS256")
    with pytest.raises(AuthenticationError):
        tokens.decode(encoded)


@pytest.mark.parametrize(
    "claim", ["exp", "iat", "nbf", "sub", "iss", "aud", "jti"]
)
def test_missing_claims(claim: str) -> None:
    """Require every access token claim on decoded tokens.

    Claim omission does not disable its validation.
    """
    tokens = JWT({"secret": KEY})
    claims = tokens.decode(tokens.issue("42"))
    del claims[claim]
    with pytest.raises(AuthenticationError):
        tokens.decode(jwt.encode(claims, KEY, algorithm="HS256"))


def test_algorithm_is_pinned() -> None:
    """Reject a token signed with another algorithm.

    Algorithm selection comes exclusively from application configuration.
    """
    tokens = JWT({"secret": KEY})
    claims = tokens.decode(tokens.issue("42"))
    encoded = jwt.encode(claims, KEY * 2, algorithm="HS512")
    with pytest.raises(AuthenticationError):
        tokens.decode(encoded)


@pytest.mark.parametrize("algorithm", ["RS256", "ES256"])
def test_asymmetric_token_signatures(algorithm: str) -> None:
    """Use configured public keys for asymmetric token validation.

    Private signing keys and public verification keys remain separate.
    """
    key = (
        rsa.generate_private_key(public_exponent=65537, key_size=2048)
        if algorithm == "RS256"
        else ec.generate_private_key(ec.SECP256R1())
    )
    private_key = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_key = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    tokens = JWT(
        {
            "algorithm": algorithm,
            "secret": private_key,
            "public_key": public_key,
        }
    )
    assert tokens.decode(tokens.issue("42"))["sub"] == "42"
    with pytest.raises(ValueError, match="require a public key"):
        JWT({"algorithm": algorithm, "secret": private_key})
