"""Verify factory state produces independent native model instances.

Factories compose ORM constructors instead of implementing a data engine.
"""

import sys
from types import ModuleType

import pytest
from tests.fixtures.account_factory import AccountFactory
from tests.fixtures.article_factory import ArticleFactory
from tests.fixtures.author_factory import AuthorFactory
from tests.fixtures.database_models import Article, Author

pytestmark = pytest.mark.unit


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


def test_callable_states_and_callbacks() -> None:
    """Apply computed states and model callbacks to fresh instances.

    Callback registration returns independent fluent factory clones.
    """
    made: list[str] = []
    factory = (
        AuthorFactory()
        .state(lambda values: {"name": str(values["name"]) + "-computed"})
        .after_making(lambda model: made.append(model.name))
    )
    model = factory.make()
    assert isinstance(model, Author)
    assert model.name == "default-computed"
    assert made == ["default-computed"]
    assert AuthorFactory().faker.email()


def test_model_factory_convention(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve a trusted conventional module and validate its model class.

    Args:
        monkeypatch: Isolate the application's conventional factory module.
    """
    module = ModuleType("database.factories.author_factory")
    module.__dict__["AuthorFactory"] = AuthorFactory
    monkeypatch.setitem(sys.modules, module.__name__, module)
    assert isinstance(Author.factory().make(), Author)
    assert Author.factory(0).make() == []
    module.__dict__["AuthorFactory"] = AccountFactory
    with pytest.raises(TypeError, match="target"):
        Author.factory()
    module.__dict__["AuthorFactory"] = object
    with pytest.raises(TypeError, match="contract"):
        Author.factory()


def test_factory_relationships() -> None:
    """Build relationships using native ORM attribute instrumentation.

    Related instances remain fresh for each factory construction.
    """
    parent = AuthorFactory().make()
    assert isinstance(parent, Author)
    article = ArticleFactory().for_(parent, "author").make()
    assert isinstance(article, Article)
    assert article.author is parent
    count = 2
    family = (
        AuthorFactory().has(ArticleFactory().count(count), "articles").make()
    )
    assert isinstance(family, Author)
    assert len(family.articles) == count
    assert all(item.author is family for item in family.articles)


def test_model_fill_assigns_mapped_attributes() -> None:
    """Assign mapped attributes fluently and reject unknown keys.

    Filling returns the same instance without persisting anything.
    """
    author = Author(name="before")

    assert author.fill({"name": "after"}) is author
    assert author.name == "after"

    with pytest.raises(AttributeError, match="no mapped attribute"):
        author.fill({"missing": "value"})
