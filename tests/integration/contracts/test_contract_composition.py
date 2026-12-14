"""Verify concrete framework objects satisfy their public contracts.

This declaration defines a documented Titancore boundary.
"""

import pytest

from titancore import Application
from titancore.contracts import Application as ApplicationContract
from titancore.contracts import ConfigRepository
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.support import Env

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


def test_application_and_environment_implement_contracts() -> None:
    """Expose runtime objects through the declared structural boundaries.

    This declaration defines a documented Titancore boundary.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())

    assert isinstance(application, ApplicationContract)
    assert isinstance(application[Env], ConfigRepository)
