"""Verify reviewed configuration boundaries.

Invalid values must not redirect resources or couple unrelated drivers.
"""

import pytest
from starlette.requests import Request as BaseRequest
from starlette.responses import Response as BaseResponse
from tests.fixtures.auth_user import AuthUser
from tests.fixtures.auth_user_provider import AuthUserProvider

from titancore import Application
from titancore.auth import Authenticate, JWTGuard
from titancore.auth.jwt import JWT
from titancore.contracts.auth import Guard
from titancore.facades import App
from titancore.hashing import HashManager

pytestmark = pytest.mark.unit


def test_jwt_rejects_null_issuer() -> None:
    """Reject a null issuer instead of converting it to text.

    Registered claim validation requires deliberate configuration.
    """
    with pytest.raises(TypeError, match="issuer"):
        JWT({"secret": "a" * 32, "issuer": None})


@pytest.mark.anyio
async def test_authentication_restores_request_identity() -> None:
    """Restore outer request and guard identities after downstream failure.

    Nested authentication must not leak its account into later middleware.
    """
    original_app = App.current_application()
    app = Application()
    user = AuthUser("one", "", "")
    guard = JWTGuard(
        JWT({"secret": "a" * 32}), AuthUserProvider([user]), HashManager({})
    )
    app.instance(Guard, guard)
    token = guard.login(user)
    request = BaseRequest(
        {
            "type": "http",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        }
    )
    previous = object()
    request.state.user = previous

    async def failing(_request: BaseRequest) -> BaseResponse:
        """Fail while the authenticated identity is selected.

        Args:
            _request: Current native request.

        Raises:
            ValueError: Expected downstream failure.
        """
        assert request.state.user is user
        assert guard.user() is user
        message = "downstream failed"
        raise ValueError(message)

    try:
        with App.using(app), pytest.raises(ValueError, match="downstream"):
            await Authenticate()(request, failing)
        assert request.state.user is previous
        assert guard.user() is None
    finally:
        await app.shutdown()
        App.set_application(original_app)
