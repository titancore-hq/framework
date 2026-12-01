"""Verify facade ownership across multiple application instances.

A current application never inherits another application's repositories.
"""

import pytest

from titanspan import Application
from titanspan.config import Repository
from titanspan.container.exceptions import ApplicationLifecycleError
from titanspan.facades import App, Config, Env
from titanspan.support import Env as Environment

pytestmark = pytest.mark.unit


def test_current_application_owns_both_repositories() -> None:
    """Prefer the selected application's values over standalone fallbacks.

    Applications remain isolated even outside an explicit facade scope.
    """
    previous = App.current_application()
    first = Application()
    first.instance(Repository, Repository({"name": "first"}))
    first.instance(Environment, Environment({"NAME": "first"}))
    Config.set_repository(Repository({"name": "fallback"}))
    Env.set_repository(Environment({"NAME": "fallback"}))
    try:
        assert Config.get("name") == "first"
        assert Env.get("NAME") == "first"
        second = Application()
        with pytest.raises(ApplicationLifecycleError, match="not ready"):
            Config.repository()
        with pytest.raises(ApplicationLifecycleError, match="not ready"):
            Env.repository()
        second.instance(Repository, Repository({"name": "second"}))
        second.instance(Environment, Environment({"NAME": "second"}))
        assert Config.get("name") == "second"
        assert Env.get("NAME") == "second"
        with App.using(first):
            assert Config.get("name") == "first"
            assert Env.get("NAME") == "first"
    finally:
        Config.set_repository(None)
        Env.set_repository(None)
        App.set_application(previous)
