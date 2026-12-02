"""Exercise JWT authentication through real API route middleware.

The application owns account retrieval and account eligibility.
"""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.auth_user_provider import AuthUserProvider

from titancore import Application
from titancore.auth import Authenticate, AuthServiceProvider, JWTGuard
from titancore.auth.exceptions import AuthenticationError
from titancore.authorization import AuthorizationServiceProvider, Authorize
from titancore.authorization import Gate as ApplicationGate
from titancore.contracts.auth import Guard, UserProvider
from titancore.contracts.authorization import Gate as GateContract
from titancore.facades import Auth, Gate
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.http import FromContainer, Kernel, inject
from titancore.hashing import Hasher, HashingServiceProvider
from titancore.http import Request
from titancore.routing import Router

if TYPE_CHECKING:
    from httpx2 import Client

    from titancore.config import Repository

pytestmark = [pytest.mark.integration, pytest.mark.architecture]
HTTP_OK = 200
HTTP_UNAUTHENTICATED = 401
HTTP_FORBIDDEN = 403
VALID_CREDENTIAL = "password"  # pragma: allowlist secret
INVALID_CREDENTIAL = "wrong"  # pragma: allowlist secret


@pytest.fixture
def auth_api(
    tmp_path: Path,
) -> tuple[Application, Kernel, AuthUserProvider]:
    """Authenticate bearer tokens and enforce route abilities.

    Guest requests and denied abilities receive API JSON errors.
    """
    app = Application(tmp_path)
    app.bootstrap_with(default_bootstrappers())
    config = cast("Repository", app["config"])
    config.set("auth.jwt.secret", "a" * 32)
    config.set("hashing", {"driver": "bcrypt", "rounds": 4})
    user = AuthUser(
        "1",
        "user@example.test",
        Hasher("bcrypt", rounds=4).make(VALID_CREDENTIAL),
    )
    users = AuthUserProvider([user])
    app.instance(UserProvider, users)
    app.register(HashingServiceProvider())
    app.register(AuthServiceProvider())
    app.register(AuthorizationServiceProvider())
    kernel = Kernel(app)
    router = cast("Router", app.make(Router))

    router.post("/login", login)
    router.get("/profile", profile).middleware(Authenticate())
    router.get("/allowed", profile).middleware(
        [Authenticate(), Authorize("read")]
    )
    router.get("/denied", profile).middleware(
        [Authenticate(), Authorize("missing")]
    )
    router.get("/policy", require_policy).middleware(Authenticate())
    router.get("/guest", guest)
    router.get("/injected", injected_profile).middleware(Authenticate())
    router.prefix("/api").middleware(Authenticate()).group(
        lambda: router.prefix("/secure")
        .middleware(Authorize("read"))
        .group(lambda: router.get("/profile", profile))
    )

    return app, kernel, users


def test_authentication_and_authorization_on_api_routes(
    auth_api: tuple[Application, Kernel, AuthUserProvider],
) -> None:
    """Authenticate bearer tokens and enforce route abilities.

    Guest requests and denied abilities receive API JSON errors.
    """
    app, kernel, users = auth_api
    user = users.users[0]
    with TestClient(kernel.asgi) as native_client:
        client = cast("Client", native_client)
        guard = cast("JWTGuard", app.make(JWTGuard))
        gate = cast("ApplicationGate", app.make(ApplicationGate))
        assert app.make(Guard) is guard
        assert app.make("auth") is guard
        assert app.make(GateContract) is gate
        assert app.make("gate") is gate
        gate.define("read", read)
        missing = client.get("/profile")
        assert missing.status_code == HTTP_UNAUTHENTICATED
        assert missing.headers["WWW-Authenticate"] == "Bearer"
        assert missing.json() == {"detail": "Unauthenticated."}
        invalid = client.post(
            "/login", json={"email": user.email, "password": INVALID_CREDENTIAL}
        )
        assert invalid.status_code == HTTP_UNAUTHENTICATED
        logged_in = client.post(
            "/login", json={"email": user.email, "password": VALID_CREDENTIAL}
        )
        assert logged_in.status_code == HTTP_OK
        token = logged_in.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/profile", headers=headers).json() == {"id": "1"}
        assert client.get("/injected", headers=headers).json() == {"id": "1"}
        grouped = client.get("/api/secure/profile", headers=headers)
        assert grouped.json() == {"id": "1"}
        assert (
            client.get("/api/secure/profile").status_code
            == HTTP_UNAUTHENTICATED
        )
        assert client.get("/allowed", headers=headers).status_code == HTTP_OK
        assert (
            client.get("/denied", headers=headers).status_code == HTTP_FORBIDDEN
        )
        assert (
            client.get("/policy", headers=headers).status_code == HTTP_FORBIDDEN
        )
        for authorization in [
            "Basic credential",
            "Bearer",
            "Bearer bad token",
            "Bearer invalid",
        ]:
            response = client.get(
                "/profile", headers={"Authorization": authorization}
            )
            assert response.status_code == HTTP_UNAUTHENTICATED
        assert client.get("/guest").json() == {"id": None}
        users.users.clear()
        assert (
            client.get("/profile", headers=headers).status_code
            == HTTP_UNAUTHENTICATED
        )


async def login(credentials: dict[str, object]) -> dict[str, str]:
    """Authenticate submitted login fields and issue a bearer token.

    Args:
        credentials: JSON login credentials.

    Returns:
        Access token.
    """
    token = await Auth.attempt(credentials)
    if token is None:
        raise AuthenticationError
    return {"access_token": token}


async def profile() -> dict[str, str | None]:
    """Return the account selected by authentication middleware.

    Account identity is scoped to this request.
    """
    assert await Auth.check()
    assert await Auth.user() is not None
    return {"id": await Auth.id()}


async def guest() -> dict[str, str | None]:
    """Read account identity on an unprotected route.

    Earlier authenticated requests must not leak into this route.
    """
    return {"id": await Auth.id()}


async def require_policy() -> dict[str, str]:
    """Exercise a gate denial raised directly from a handler.

    The HTTP kernel renders expected access exceptions.
    """
    await Gate.authorize("missing")
    return {"status": "allowed"}


def read(_user: object) -> bool:
    """Allow the configured read ability.

    Args:
        _user: Account passed to the ability.

    Returns:
        True for this ability.
    """
    return True


@inject
async def injected_profile(
    guard: FromContainer[Guard],
    request: FromContainer[Request],
) -> dict[str, str | None]:
    """Resolve authentication through request dependency injection.

    Args:
        guard: The same application guard used by authentication middleware.
        request: Framework HTTP request sharing the authenticated account.

    Returns:
        Scoped account identity.
    """
    assert request.user() is guard.user()
    return {"id": guard.id()}
