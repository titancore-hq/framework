"""Test the documentation navigation and static URL helpers.

The fixtures exercise route coverage and preservation of older Pages URLs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from docs.scripts.add_clean_url_aliases import add_clean_url_aliases
from docs.scripts.check_navigation import validate_documentation_navigation

if TYPE_CHECKING:
    from pathlib import Path


def test_accepts_complete_navigation_with_nested_sections(
    tmp_path: Path,
) -> None:
    """Accept complete page coverage and nested section index pages.

    Home pages are implicit, while all other active pages appear in the
    configured navigation tree.
    """
    _add_pages(
        tmp_path,
        [
            "index.md",
            "guide.md",
            "architecture/decisions/index.md",
            "architecture/decisions/0001-example.md",
        ],
    )
    navigation = [
        "guide.md",
        {
            "Decision records": [
                "architecture/decisions/index.md",
                "architecture/decisions/0001-example.md",
            ]
        },
    ]

    assert validate_documentation_navigation(tmp_path, navigation) == []


def test_excludes_the_404_page_from_navigation(tmp_path: Path) -> None:
    """Allow a generated 404 page to remain outside the sidebar.

    Zensical serves the 404 page without listing it as a normal destination.
    """
    _add_pages(tmp_path, ["index.md", "404.md", "guide.md"])

    assert validate_documentation_navigation(tmp_path, ["guide.md"]) == []


def test_reports_pages_missing_from_navigation(tmp_path: Path) -> None:
    """Report active content pages without a navigation destination.

    Each publishable Markdown page other than the home and 404 pages must
    appear in the configured navigation.
    """
    _add_pages(tmp_path, ["guide.md", "container/scopes.md"])

    errors = validate_documentation_navigation(tmp_path, ["guide.md"])

    assert any("container/scopes.md" in error for error in errors)
    assert any("missing from navigation" in error for error in errors)


def test_reports_missing_navigation_destinations(tmp_path: Path) -> None:
    """Report nonexistent page paths inside titled sections.

    External links are allowed, but local destinations must resolve to pages.
    """
    _add_pages(tmp_path, ["guide.md"])
    navigation = [
        {"Guides": ["guide.md", "missing.md"]},
        {"Missing section": ["missing-nav.md"]},
        {"External": "https://example.com/"},
    ]

    errors = validate_documentation_navigation(tmp_path, navigation)

    assert any("missing.md" in error for error in errors)
    assert any("missing-nav.md" in error for error in errors)


def test_detects_duplicate_folder_index_destinations(tmp_path: Path) -> None:
    """Treat folder paths and explicit index paths as the same page.

    A destination must occur once even when both forms resolve to one file.
    """
    _add_pages(tmp_path, ["container/index.md"])

    errors = validate_documentation_navigation(
        tmp_path,
        [{"Container": ["container/", "container/index.md"]}],
    )

    assert any("Duplicate navigation" in error for error in errors)


def test_rejects_missing_or_malformed_navigation(tmp_path: Path) -> None:
    """Reject configuration values that are not a navigation array.

    The project config must provide a list of paths and titled sections.
    """
    errors = validate_documentation_navigation(tmp_path, {})

    assert any("must be an array" in error for error in errors)


def test_reports_missing_nested_section_pages(tmp_path: Path) -> None:
    """Reject a section that points to a nonexistent index page.

    Section nesting does not make missing local destinations valid.
    """
    _add_pages(tmp_path, ["guide.md"])

    errors = validate_documentation_navigation(
        tmp_path,
        [{"Missing": ["missing/index.md"]}, "guide.md"],
    )

    assert any("missing/index.md" in error for error in errors)


def test_adds_aliases_for_nested_directory_pages(tmp_path: Path) -> None:
    """Create sibling HTML routes with relative links preserved.

    These files keep extensionless and ``.html`` routes available on Pages.
    """
    _write_site_pages(tmp_path)

    add_clean_url_aliases(tmp_path)

    architecture = (tmp_path / "architecture.html").read_text(encoding="utf-8")
    assert '<base href="./architecture/">' in architecture
    assert '"base":"/framework/"' in architecture
    assert "architecture" in architecture
    scopes = (tmp_path / "container/scopes.html").read_text(encoding="utf-8")
    assert '<base href="./scopes/">' in scopes
    assert '"base":"/framework/"' in scopes
    assert "scopes" in scopes
    assert (tmp_path / "index.html").read_text(encoding="utf-8") == (
        "<html><head></head><body>home</body></html>"
    )
    not_found = (tmp_path / "404.html").read_text(encoding="utf-8")
    assert '"base":"/framework/"' in not_found


def test_rejects_conflicting_alias_files(tmp_path: Path) -> None:
    """Refuse to overwrite an unrelated sibling HTML page.

    Existing route content is retained when an alias cannot be created safely.
    """
    architecture = tmp_path / "architecture"
    architecture.mkdir()
    (architecture / "index.html").write_text(
        "<html><head></head><body>page</body></html>", encoding="utf-8"
    )
    (tmp_path / "architecture.html").write_text("other", encoding="utf-8")

    with pytest.raises(FileExistsError, match=r"architecture\.html"):
        add_clean_url_aliases(tmp_path)


def _add_pages(root: Path, pages: list[str]) -> None:
    """Create simple Markdown pages for navigation fixtures.

    Args:
        root: Temporary content directory.
        pages: Relative Markdown page paths to create.
    """
    for page in pages:
        target = root / page
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# Fixture\n", encoding="utf-8")


def _write_site_pages(root: Path) -> None:
    """Create generated site indexes for alias fixtures.

    Args:
        root: Temporary site directory.
    """
    site_pages = (
        ("index.html", "<html><head></head><body>home</body></html>"),
        (
            "404.html",
            '<html><head><script id="__config" '
            'type="application/json">{"base":"/framework"}'
            "</script></head><body>not found</body></html>",
        ),
        (
            "architecture/index.html",
            '<html><head><script id="__config" '
            'type="application/json">{"base":".."}'
            "</script></head><body>architecture</body></html>",
        ),
        (
            "container/scopes/index.html",
            '<html><head><script id="__config" '
            'type="application/json">{"base":".."}'
            "</script></head><body>scopes</body></html>",
        ),
    )
    for relative, contents in site_pages:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")
