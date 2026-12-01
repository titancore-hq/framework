"""Verify the structural repository contract.

This declaration defines a documented Titanspan boundary.
"""

from typing import cast

import pytest

from titanspan.contracts import ConfigRepository

pytestmark = pytest.mark.unit


class FakeRepository:
    """Implement the repository protocol for runtime checks.

    This declaration defines a documented Titanspan boundary.
    """

    def has(self, key: str) -> bool:
        """Report whether a key exists.

        This declaration defines a documented Titanspan boundary.
        """
        return key == "present"

    def get(self, key: object, default: object = None) -> object:
        """Return a value or the requested default.

        This declaration defines a documented Titanspan boundary.
        """
        if isinstance(key, str):
            return "value" if self.has(key) else default
        if isinstance(key, dict):
            mapping = cast("dict[str, object]", key)
            return {
                name: self.get(name, fallback)
                for name, fallback in mapping.items()
            }
        names = cast("list[str]", key)
        return {name: self.get(name, default) for name in names}

    def all(self) -> dict[str, object]:
        """Return all fake values.

        This declaration defines a documented Titanspan boundary.
        """
        return {"present": "value"}

    def set(self, key: object, value: object = None) -> None:
        """Accept a repository update.

        This declaration defines a documented Titanspan boundary.
        """
        del key, value

    def prepend(self, key: str, value: object) -> None:
        """Accept a list prepend.

        This declaration defines a documented Titanspan boundary.
        """
        del key, value

    def push(self, key: str, value: object) -> None:
        """Accept a list append.

        This declaration defines a documented Titanspan boundary.
        """
        del key, value

    def string(self, key: str, default: str | None = None) -> str:
        """Return a string value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("str", self.get(key, default))

    def integer(self, key: str, default: int | None = None) -> int:
        """Return an integer value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("int", self.get(key, default))

    def float(self, key: str, default: float | None = None) -> float:
        """Return a float value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("float", self.get(key, default))

    def boolean(self, key: str, default: bool | None = None) -> bool:
        """Return a boolean value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("bool", self.get(key, default))

    def list(
        self,
        key: str,
        default: list[object] | None = None,
    ) -> list[object]:
        """Return a list value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("list[object]", self.get(key, default))

    def dict(
        self,
        key: str,
        default: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Return a dictionary value.

        This declaration defines a documented Titanspan boundary.
        """
        return cast("dict[str, object]", self.get(key, default))

    def __contains__(self, key: object) -> bool:
        """Check a key using the protocol's containment operation.

        This declaration defines a documented Titanspan boundary.
        """
        return isinstance(key, str) and self.has(key)

    def __getitem__(self, key: str) -> object:
        """Return one stored value.

        This declaration defines a documented Titanspan boundary.
        """
        return self.get(key)

    def __setitem__(self, key: str, value: object) -> None:
        """Store one value.

        This declaration defines a documented Titanspan boundary.
        """
        del key, value

    def __delitem__(self, key: str) -> None:
        """Delete one value.

        This declaration defines a documented Titanspan boundary.
        """
        del key


def test_repository_protocol_accepts_structural_implementation() -> None:
    """Recognize an object implementing the repository protocol.

    This declaration defines a documented Titanspan boundary.
    """
    assert isinstance(FakeRepository(), ConfigRepository)


def test_repository_protocol_rejects_incomplete_objects() -> None:
    """Reject objects that do not provide the full protocol surface.

    This declaration defines a documented Titanspan boundary.
    """
    assert not isinstance(object(), ConfigRepository)
