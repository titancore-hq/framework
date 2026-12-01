"""Expose reusable fixtures shared across runtime test modules.

The package keeps shared SQLAlchemy models discoverable by their module path.
"""

from tests.fixtures.database_models import Article, Author

__all__ = [
    "Article",
    "Author",
]
