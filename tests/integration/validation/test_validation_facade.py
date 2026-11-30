"""Verify Validation facades resolve through the current Dishka scope.

Application configuration controls the shared Pydantic adapter.
"""

import pytest

from titanspan.config import Repository
from titanspan.contracts.validation import ValidationService
from titanspan.facades import App, Validation
from titanspan.foundation import Application
from titanspan.validation import (
    ValidationException,
    ValidationServiceProvider,
)

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


async def test_validation_facade_uses_configured_application_service() -> None:
    """Resolve one configured validator from Dishka and its facade.

    Strict application settings reject values that Pydantic could coerce.
    """
    application = Application(
        config_repository=Repository({"validation": {"strict": True}}),
        providers=(ValidationServiceProvider(),),
    )

    async with application:
        service = await App.make(ValidationService)
        assert Validation.resolve_service() is service

        with pytest.raises(ValidationException):
            Validation.validate({"count": "4"}, dict[str, int])

        result = Validation.make({"count": 4}, dict[str, int])
        assert result.is_valid
        assert result.data == {"count": 4}
