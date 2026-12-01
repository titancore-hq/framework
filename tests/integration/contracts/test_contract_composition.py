"""Verify concrete framework objects satisfy their public contracts.

This declaration defines a documented Titanspan boundary.
"""

import pytest

from titanspan import Application
from titanspan.contracts import Application as ApplicationContract
from titanspan.contracts import ConfigRepository
from titanspan.foundation.bootstrap import default_bootstrappers

pytestmark = [pytest.mark.integration, pytest.mark.architecture]


def test_application_and_environment_implement_contracts() -> None:
    """Expose runtime objects through the declared structural boundaries.

    This declaration defines a documented Titanspan boundary.
    """
    application = Application()
    application.bootstrap_with(default_bootstrappers())

    assert isinstance(application, ApplicationContract)
    assert isinstance(application["env"], ConfigRepository)
