"""Exercise a protected AI endpoint through standard framework bootstrap.

The test uses PostgreSQL, Redis, and a deterministic chat model.
"""

from os import environ
from secrets import token_urlsafe

import pytest
from fastapi import Depends, status
from httpx2 import ASGITransport, AsyncClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import RedisDsn, SecretStr
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import Mapped, mapped_column

from titanspan.ai import ModelProvider
from titanspan.auth import (
    AuthProvider,
    AuthSettings,
    Credentials,
    LoginRecord,
    Principal,
    require_user,
)
from titanspan.config.application import CacheConfig, DatabaseConfig
from titanspan.database.orm import Model
from titanspan.facades import DB, App, Auth, Cache, Event, Hash, Log
from titanspan.foundation import ApplicationSettings, bootstrap

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class Account(Model):
    """Represent an application-owned database identity.

    The framework does not own this schema or lookup policy.
    """

    __tablename__ = "mvp_accounts"
    username: Mapped[str] = mapped_column(primary_key=True)
    password_hash: Mapped[str]


async def _account(username: str) -> LoginRecord | None:
    """Find an account through the active request session.

    Return the application-owned authentication record.
    """
    row = await Account.find(username)
    if row is None:
        return None
    return LoginRecord(Principal(row.username), row.password_hash)


async def _subject(identifier: str) -> Principal | None:
    """Resolve an active principal through the request session.

    A missing database account cannot authenticate.
    """
    record = await _account(identifier)
    return None if record is None else record.principal


async def test_protected_native_ai_endpoint_uses_standard_services() -> None:
    """Run a protected AI request with database lookup and Redis caching.

    Verify that ordinary cache clearing leaves unrelated Redis data intact.
    """
    url = environ["TITANSPAN_SMOKE_POSTGRES"].replace(
        "postgresql:",
        "postgresql+psycopg:",
    )
    settings = ApplicationSettings(
        database=DatabaseConfig(url=url),
        cache=CacheConfig(url=RedisDsn(environ["TITANSPAN_SMOKE_CACHE"])),
    )
    auth = AuthSettings(
        signing_key=SecretStr(token_urlsafe(40)),
        issuer="titanspan-smoke",
        audience="protected-api",
    )
    app = bootstrap(
        settings,
        providers=(
            AuthProvider(auth, _account, _subject),
            ModelProvider(
                lambda: FakeListChatModel(responses=["deterministic"]),
                lambda: DeterministicFakeEmbedding(size=8),
            ),
        ),
    )
    events: list[str] = []

    async def received(event: str) -> None:
        """Record the event sent by the protected endpoint.

        Blinker dispatches it to this application only.
        """
        events.append(event)

    @app.asgi.post("/token")
    async def issue(credentials: Credentials) -> dict[str, str | None]:
        """Issue a bearer token from application-owned credentials.

        The account resolver queries the active native session.
        """
        return {"token": await Auth.attempt(credentials)}

    @app.asgi.get("/ai", dependencies=[Depends(require_user)])
    async def generate() -> dict[str, str]:
        """Invoke the configured model for an authenticated account.

        Record the event and cache the result under the trusted identity.
        """
        principal = await Auth.user()
        assert principal is not None
        model = await App.make(BaseChatModel)
        response = await model.ainvoke("local prompt")
        answer = response.text
        await Cache.put(principal.identifier, answer, ttl=30)
        Log.info("generation finished")
        await Event.dispatch(principal.identifier)
        return {"answer": answer}

    async with app:
        engine = await app.make(AsyncEngine)
        async with engine.begin() as connection:
            await connection.run_sync(
                Model.metadata.create_all,
                tables=[Model.metadata.tables[Account.__tablename__]],
            )
        raw = await app.make(Redis)
        await raw.set("outside-framework-cache", "retained")
        Event.listen(str, received)
        password = token_urlsafe(18)
        async with app.scope(), DB.transaction():
            await Account.create(
                username="alice",
                password_hash=await Hash.make_async(password),
            )
        async with AsyncClient(
            transport=ASGITransport(app=app.asgi),
            base_url="http://test",
        ) as client:
            denied = await client.get("/ai")
            assert denied.status_code == status.HTTP_401_UNAUTHORIZED
            login = await client.post(
                "/token",
                json={"username": "alice", "password": password},
            )
            token = login.json()["token"]
            assert isinstance(token, str)
            result = await client.get(
                "/ai",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert result.json() == {"answer": "deterministic"}
        assert await Cache.get("alice") == "deterministic"
        assert events == ["alice"]
        await Cache.clear()
        assert await Cache.get("alice") is None
        assert await raw.get("outside-framework-cache") == b"retained"


async def test_redis_cache_prefix_isolates_applications(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Isolate writes and clearing on a shared Redis database.

    Both applications can cache their own value under the same logical key.
    """
    monkeypatch.setenv("CACHE__URL", environ["TITANSPAN_SMOKE_CACHE"])
    monkeypatch.setenv("CACHE__PREFIX", "first:cache:")
    first = bootstrap()
    monkeypatch.setenv("CACHE__PREFIX", "second:cache:")
    second = bootstrap()
    async with first:
        await Cache.put("shared", "first", ttl=60)
        async with second:
            assert await Cache.get("shared") is None
            await Cache.put("shared", "second", ttl=60)
            await Cache.clear()
            assert await Cache.get("shared") is None
        assert await Cache.get("shared") == "first"
        await Cache.clear()
