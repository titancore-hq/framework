"""Verify factory state produces independent native model instances.

Factories compose ORM constructors instead of implementing a data engine.
"""

import pytest
from tests.fixtures.database_models import Author

from titancore.database.factories import Factory

pytestmark = pytest.mark.unit


class AuthorFactory(Factory[Author]):
    """Define application-owned fixture defaults.

    The framework owns count and state composition.
    """

    model = Author

    def definition(self) -> dict[str, object]:
        """Return attributes accepted by the native mapped constructor.

        Returns:
            A new attribute mapping for each model.
        """
        return {"name": "default"}


def test_factory_count_state_and_overrides_are_isolated() -> None:
    """Build independent definitions without mutating the original factory.

    An explicit empty count produces an empty collection.
    """
    factory = AuthorFactory()
    models = factory.count(2).state({"name": "state"}).make()
    assert isinstance(models, list)
    assert [item.name for item in models] == ["state", "state"]
    single = factory.make({"name": "override"})
    assert isinstance(single, Author)
    assert single.name == "override"
    assert isinstance(factory.make(), Author)
    assert factory.count(0).make() == []
    with pytest.raises(ValueError, match="nonnegative"):
        factory.count(-1)
