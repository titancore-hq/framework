"""Exercise password login and protected request identity.

The application supplies its own account resolution callbacks.
"""

from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

import jwt
import pytest
from fastapi import Depends, status
from httpx2 import ASGITransport, AsyncClient
from pydantic import SecretStr

from titanspan.auth import (
    AuthProvider,
    AuthSettings,
    Credentials,
    LoginRecord,
    Principal,
    require_user,
)
from titanspan.facades import Auth, Hash
from titanspan.foundation import bootstrap

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_bearer_identity_lives_in_one_request() -> None:
    """Verify login, protected access, and unauthenticated rejection.

    Hash the password using the same application's configured service.
    """
    records: dict[str, LoginRecord] = {}

    async def lookup(username: str) -> LoginRecord | None:
        """Find an application-owned credential record.

        Unknown accounts return None.
        """
        return records.get(username)

    async def subject(identifier: str) -> Principal | None:
        """Resolve the current subject from application state.

        The resolver controls whether the identity is still active.
        """
        record = records.get(identifier)
        return record.principal if record is not None else None

    settings = AuthSettings(
        signing_key=SecretStr(token_urlsafe(40)),
        issuer="test",
        audience="test-api",
    )
    app = bootstrap(providers=(AuthProvider(settings, lookup, subject),))

    @app.asgi.get("/identity", dependencies=[Depends(require_user)])
    async def protected() -> dict[str, str]:
        """Return the current request identity.

        The native dependency checks the bearer token first.
        """
        user = await Auth.user()
        assert user is not None
        assert await Auth.check()
        return {"subject": user.identifier}

    @app.asgi.get("/anonymous")
    async def anonymous() -> dict[str, bool]:
        """Check that authentication from another request did not leak.

        No bearer dependency is installed on this route.
        """
        return {"authenticated": await Auth.check()}

    async with app:
        password = token_urlsafe(16)
        hashed = await Hash.make_async(password)
        assert await Hash.check_async(password, hashed)
        assert not Hash.needs_rehash(hashed)
        records["alice"] = LoginRecord(Principal("alice"), hashed)
        token = await Auth.attempt(
            Credentials(username="alice", password=SecretStr(password))
        )
        assert token is not None
        assert (
            await Auth.attempt(
                Credentials(
                    username="alice", password=SecretStr(token_urlsafe(16))
                ),
            )
            is None
        )
        assert (
            await Auth.attempt(
                Credentials(username="missing", password=SecretStr(password)),
            )
            is None
        )
        async with AsyncClient(
            transport=ASGITransport(app=app.asgi),
            base_url="http://test",
        ) as client:
            assert (
                await client.get("/identity")
            ).status_code == status.HTTP_401_UNAUTHORIZED
            denied = await client.get(
                "/identity",
                headers={"Authorization": "Bearer invalid"},
            )
            assert denied.status_code == status.HTTP_401_UNAUTHORIZED
            now = datetime.now(UTC)
            expired = jwt.encode(
                {
                    "sub": "alice",
                    "iss": settings.issuer,
                    "aud": settings.audience,
                    "iat": now - timedelta(minutes=2),
                    "exp": now - timedelta(minutes=1),
                },
                settings.signing_key.get_secret_value(),
                algorithm="HS256",
            )
            stale = await client.get(
                "/identity",
                headers={"Authorization": f"Bearer {expired}"},
            )
            assert stale.status_code == status.HTTP_401_UNAUTHORIZED
            response = await client.get(
                "/identity",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.json() == {"subject": "alice"}
            assert (await client.get("/anonymous")).json() == {
                "authenticated": False,
            }
            records.clear()
            denied = await client.get(
                "/identity",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert denied.status_code == status.HTTP_401_UNAUTHORIZED
