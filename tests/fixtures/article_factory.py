"""Provide relationship defaults for native ORM factory tests.

The parent factory supplies the relationship identity.
"""

from tests.fixtures.database_models import Article

from titancore.database.factories import Factory


class ArticleFactory(Factory[Article]):
    """Declare native article fixture data.

    SQLAlchemy owns relationship assignment and cascade persistence.
    """

    model = Article

    def definition(self) -> dict[str, object]:
        """Return valid vector and title attributes.

        Returns:
            Independent article defaults.
        """
        return {"title": "factory article", "embedding": [1.0, 0.0, 0.0]}
