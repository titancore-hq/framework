"""Validate Zensical navigation against published Markdown pages.

The navigation in ``zensical.toml`` is the source of truth. This check keeps
every active page reachable and rejects missing or duplicate destinations.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from typing import cast
from urllib.parse import unquote, urlsplit

__all__ = ["main", "validate_documentation_navigation"]


def validate_documentation_navigation(
    docs_root: Path,
    navigation: object,
) -> list[str]:
    """Check that navigation covers each active Markdown page.

    Args:
        docs_root: Directory containing the documentation source pages.
        navigation: Parsed ``project.nav`` value from Zensical configuration.

    Returns:
        Human-readable diagnostics for invalid navigation entries.
    """
    return _NavigationValidator(docs_root, navigation).validate()


class _NavigationValidator:
    """Validate page destinations in one Zensical project navigation tree.

    It records each listed page once and reports active content left unlisted.
    """

    def __init__(self, docs_root: Path, navigation: object) -> None:
        """Store the inputs and state used by a navigation validation pass.

        Args:
            docs_root: Directory containing the documentation source pages.
            navigation: Parsed ``project.nav`` configuration value.
        """
        self.root = docs_root.resolve()
        self.navigation = navigation
        self.errors: list[str] = []
        self.pages_by_route: dict[str, str] = {}
        self.included_pages: dict[str, str] = {}

    def validate(self) -> list[str]:
        """Check route uniqueness, navigation entries, and page coverage.

        Returns:
            Human-readable diagnostics for invalid navigation entries.
        """
        if not isinstance(self.navigation, list):
            return ["Zensical navigation must be an array."]

        self._index_pages()
        self._visit(cast("list[object]", self.navigation), "navigation")
        self._report_unlisted_pages()
        return self.errors

    def _index_pages(self) -> None:
        """Index active Markdown pages and report duplicate routes.

        Pages with folder index files share a route with their folder name.
        """
        for page in _collect_markdown_pages(self.root):
            relative = page.relative_to(self.root).as_posix()
            route = _route_for_page(relative)
            if route in self.pages_by_route:
                self.errors.append(
                    f'Multiple pages resolve to the route "/{route}".'
                )
            self.pages_by_route[route] = relative

    def _visit(self, entries: list[object], source: str) -> None:
        """Visit paths and titled sections from a Zensical navigation list.

        Args:
            entries: Page paths and titled sections to inspect.
            source: Section label used in any resulting diagnostic.
        """
        for entry in entries:
            if isinstance(entry, str):
                self._include_page(entry, source)
                continue

            mapping = _string_mapping(entry)
            if mapping is None or len(mapping) != 1:
                self.errors.append(
                    f"{source} contains an invalid navigation item."
                )
                continue

            label, destination = next(iter(mapping.items()))
            if isinstance(destination, str):
                self._include_page(destination, f"{source} > {label}")
            elif isinstance(destination, list):
                self._visit(destination, f"{source} > {label}")
            else:
                self.errors.append(
                    f'{source} item "{label}" must be a path or section.'
                )

    def _include_page(self, destination: str, source: str) -> None:
        """Resolve a page path and record its unique navigation destination.

        Args:
            destination: Markdown path or external URL from ``project.nav``.
            source: Section label used in any resulting diagnostic.
        """
        parsed = urlsplit(destination)
        if parsed.scheme or parsed.netloc:
            return

        route = _normalize_route(parsed.path)
        page = self.pages_by_route.get(route)
        if page is None:
            self.errors.append(
                f'{source} destination "{destination}" does not resolve '
                "to a page."
            )
            return
        if page in self.included_pages:
            self.errors.append(
                f'Duplicate navigation destination "/{route}" targets {page}.'
            )
            return
        self.included_pages[page] = source

    def _report_unlisted_pages(self) -> None:
        """Report active pages that should not be listed in the sidebar.

        The homepage and the site's 404 page are intentionally hidden.
        """
        for route, page in self.pages_by_route.items():
            if route in {"", "404"}:
                continue
            if page not in self.included_pages:
                self.errors.append(
                    f'Published page "{page}" is missing from navigation.'
                )


def _collect_markdown_pages(root: Path) -> list[Path]:
    """Collect active Markdown pages below the configured content directory.

    Args:
        root: Documentation content directory.

    Returns:
        Markdown paths that Zensical can publish.
    """
    if not root.is_dir():
        return []
    return sorted(
        page
        for page in root.rglob("*.md")
        if page.is_file()
        and page.name != "AGENTS.md"
        and not any(
            part.startswith((".", "_")) for part in page.relative_to(root).parts
        )
    )


def _route_for_page(relative: str) -> str:
    """Convert a content path to its case-insensitive route key.

    Args:
        relative: Markdown path relative to ``docs_root``.

    Returns:
        Route key without a leading or trailing slash or file extension.
    """
    return _normalize_route(relative)


def _normalize_route(destination: str) -> str:
    """Normalize Markdown paths and index aliases to canonical routes.

    Args:
        destination: A page path or URL path from navigation.

    Returns:
        Canonical route key without a Markdown extension.
    """
    normalized = unquote(destination).replace("\\", "/")
    normalized = normalized.lstrip("/").rstrip("/")
    if normalized.lower().endswith(".md"):
        normalized = normalized[:-3]
    if normalized.lower() == "index":
        return ""
    if normalized.lower().endswith("/index"):
        normalized = normalized[:-6]
    return normalized.lower()


def _string_mapping(value: object) -> dict[str, object] | None:
    """Narrow TOML values to dictionaries with string keys.

    Args:
        value: Parsed TOML value.

    Returns:
        A string-keyed dictionary or ``None`` for another shape.
    """
    if not isinstance(value, dict):
        return None

    raw_mapping = cast("dict[object, object]", value)
    mapping: dict[str, object] = {}
    for key, item in raw_mapping.items():
        if not isinstance(key, str):
            return None
        mapping[key] = item
    return mapping


def main() -> int:
    """Validate navigation from the repository's Zensical configuration.

    Returns:
        Zero when navigation is complete, or one when diagnostics are found.
    """
    docs_directory = Path(__file__).resolve().parents[1]
    config_path = docs_directory / "zensical.toml"
    try:
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        message = f"Unable to read Zensical configuration: {error}\n"
        sys.stderr.write(message)
        return 1

    project = _string_mapping(config.get("project"))
    if project is None:
        sys.stderr.write("Zensical configuration must define [project].\n")
        return 1

    docs_dir = project.get("docs_dir")
    if not isinstance(docs_dir, str):
        sys.stderr.write("Zensical project.docs_dir must be a string.\n")
        return 1

    content_root = (config_path.parent / docs_dir).resolve()
    errors = validate_documentation_navigation(
        content_root,
        project.get("nav"),
    )
    if errors:
        for error in errors:
            sys.stderr.write(f"{error}\n")
        return 1

    sys.stdout.write("Documentation navigation check passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
