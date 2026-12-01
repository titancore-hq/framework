"""Verify the framework facades delegate to owned application services.

The tests keep facade behavior independent from HTTP and PostgreSQL services.
"""

from pathlib import Path
from typing import cast

import pytest

from titanspan.config import Repository as ConfigRepository
from titanspan.container import Container, Provider
from titanspan.database import Database
from titanspan.facades import DB, App, Config, Env
from titanspan.support import Env as EnvironmentRepository

pytestmark = pytest.mark.unit
FLOAT_VALUE = 1.5


def test_repository_facades_delegate_to_owned_repositories() -> None:
    """Expose framework-shaped repository access through facade classes.

    The facades should not duplicate repository storage or lookup semantics.
    """
    config = ConfigRepository(
        {
            "app": {"name": "Titanspan"},
            "values": {
                "integer": 1,
                "float": FLOAT_VALUE,
                "boolean": True,
                "list": ["one"],
                "dict": {"key": "value"},
            },
        }
    )
    environment = EnvironmentRepository(
        {
            "APP_ENV": "testing",
            "VALUES": {
                "integer": 1,
                "float": FLOAT_VALUE,
                "boolean": True,
                "list": ["one"],
                "dict": {"key": "value"},
            },
        }
    )
    Config.set_repository(config)
    Env.set_repository(environment)

    try:
        assert Config.repository() is config
        assert Config.get("app.name") == "Titanspan"
        assert Config.has("app.name")
        Config.set("app.debug", True)
        assert Config.boolean("app.debug") is True
        assert Config.get(["app.name", "missing"], "fallback") == {
            "app.name": "Titanspan",
            "missing": "fallback",
        }
        assert Config.get({"missing": "fallback"}) == {
            "missing": "fallback",
        }
        Config.set({"values.added": "value"})
        Config.prepend("values.list", "zero")
        Config.push("values.list", "two")
        config_values = cast("dict[str, object]", Config.all()["values"])
        assert config_values["added"] == "value"
        assert Config.string("app.name") == "Titanspan"
        assert Config.integer("values.integer") == 1
        assert Config.float("values.float") == FLOAT_VALUE
        assert Config.list("values.list") == ["zero", "one", "two"]
        assert Config.dict("values.dict") == {"key": "value"}

        assert Env.repository() is environment
        assert Env.has("APP_ENV")
        assert Env.string("APP_ENV") == "testing"
        assert Env.get("missing", "fallback") == "fallback"
        assert Env.get(["APP_ENV", "missing"], "fallback") == {
            "APP_ENV": "testing",
            "missing": "fallback",
        }
        assert Env.get({"missing": "fallback"}) == {
            "missing": "fallback",
        }
        Env.set({"VALUES.added": "value"})
        Env.set("VALUES.scalar", "value")
        Env.prepend("VALUES.list", "zero")
        Env.push("VALUES.list", "two")
        environment_values = cast(
            "dict[str, object]",
            Env.all()["VALUES"],
        )
        assert environment_values["added"] == "value"
        assert Env.integer("VALUES.integer") == 1
        assert Env.float("VALUES.float") == FLOAT_VALUE
        assert Env.boolean("VALUES.boolean") is True
        assert Env.list("VALUES.list") == ["zero", "one", "two"]
        assert Env.dict("VALUES.dict") == {"key": "value"}
    finally:
        Config.set_repository(None)
        Env.set_repository(None)


def test_repository_facades_create_empty_fallbacks() -> None:
    """Keep repository facades usable before bootstrap has run.

    The fallback remains an in-memory repository and is replaced by bootstrap.
    """
    Config.set_repository(None)
    Env.set_repository(None)

    assert Config.repository().all() == {}
    assert Env.repository().all() == {}

    Config.set_repository(None)
    Env.set_repository(None)


def test_app_facade_delegates_to_the_current_container() -> None:
    """Expose application registration and resolution through ``App``.

    The facade is only a proxy; the container remains the owner of bindings.
    """
    application = Container()
    service = object()
    App.set_application(application)

    try:
        assert App.register(Provider()) is App
        App.instance("service", service)
        App.bind("transient", lambda: object())
        App.singleton("shared", lambda: object())
        App.rebind("shared", lambda: service)
        App.alias("service", "aliased")
        assert App.application() is application
        assert App.bound("service")
        assert App.make("service") is service
        assert App.make("aliased") is service
        assert App.make("shared") is service

        def return_value(value: object) -> object:
            """Return the explicitly supplied value.

            The helper gives the facade a typed callback for delegation.
            """
            return value

        assert App.call(return_value, {"value": service}) is service
    finally:
        App.set_application(None)


@pytest.mark.anyio
async def test_app_facade_resolves_async_services() -> None:
    """Forward asynchronous resolution to the active application container.

    The facade does not construct a second resolver for asynchronous calls.
    """
    application = Container()
    App.set_application(application)

    try:
        App.instance("service", "value")
        await application.startup()
        assert await App.get("service") == "value"
    finally:
        await application.shutdown()
        App.clear_application(application)


def test_app_facade_rejects_calls_without_an_active_application() -> None:
    """Report missing application ownership instead of hiding configuration.

    A different container must not clear the active facade owner.
    """
    App.set_application(None)

    with pytest.raises(RuntimeError, match="no active application"):
        App.application()

    application = Container()
    other = Container()
    App.set_application(application)
    App.clear_application(other)
    assert App.application() is application
    App.set_application(None)


@pytest.mark.anyio
async def test_database_facade_delegates_lifecycle_configuration(
    tmp_path: Path,
) -> None:
    """Expose the configured database and migration boundary through ``DB``.

    Creating the adapter does not open a PostgreSQL connection.
    """
    database = Database("postgresql://testuser@localhost/app")
    DB.set_database(database)

    try:
        assert DB.database() is database
        assert DB.migration_config(script_location=tmp_path).get_main_option(
            "script_location"
        ) == str(tmp_path)
        assert DB.session() is not None
        assert DB.connection() is not None
        await DB.dispose()
    finally:
        DB.set_database(None)
        await database.dispose()


def test_database_facade_requires_an_active_database() -> None:
    """Fail clearly when database access is requested before registration.

    Database configuration remains explicit rather than silently constructing
    a connection with unknown credentials.
    """
    DB.set_database(None)

    with pytest.raises(RuntimeError, match="no active database"):
        DB.database()
