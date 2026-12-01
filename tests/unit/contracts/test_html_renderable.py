"""Verify the structural HTML rendering contract.

The protocol documents the trusted markup boundary without owning rendering.
"""

import pytest

from titanspan.contracts import HtmlRenderable

pytestmark = pytest.mark.unit


class FakeRenderable:
    """Provide trusted markup through the protocol's method.

    The fake keeps the runtime protocol check independent of rendering code.
    """

    def to_html(self) -> str:
        """Return the markup produced by the fake renderer.

        The value represents the trusted HTML boundary under test.
        """
        return "<p>hello</p>"


def test_html_renderable_accepts_structural_implementation() -> None:
    """Recognize objects that expose the trusted HTML method.

    Runtime-checkable protocols validate the method name structurally.
    """
    renderable = FakeRenderable()

    assert isinstance(renderable, HtmlRenderable)
    assert renderable.to_html() == "<p>hello</p>"


def test_html_renderable_rejects_incomplete_objects() -> None:
    """Reject values that do not expose the rendering method.

    A plain object cannot satisfy the protocol without the required method.
    """
    assert not isinstance(object(), HtmlRenderable)
