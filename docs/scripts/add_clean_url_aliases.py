"""Create legacy clean URL aliases for generated directory pages.

Directory index files provide slash URLs. Sibling HTML files preserve the
extensionless and ``.html`` routes already used by the documentation.
"""

from __future__ import annotations

import argparse
import json
import re
from enum import StrEnum
from pathlib import Path
from typing import cast

__all__ = ["add_clean_url_aliases", "main"]
CONFIG_SCRIPT = re.compile(
    rb'(<script id="__config" type="application/json">)(.*?)(</script>)',
    re.DOTALL,
)


class _GeneratedPageIssue(StrEnum):
    MISSING_HEAD = "has no <head> element"
    MISSING_CONFIG = "has no config script"
    INVALID_CONFIG = "has invalid config JSON"
    CONFIG_NOT_OBJECT = "has a config value that is not an object"


class _GeneratedPageError(ValueError):
    """Report malformed Zensical output before publishing a broken site.

    The site builder must emit valid page structure and configuration before
    route aliases can be created safely.
    """

    def __init__(self, page: Path, issue: _GeneratedPageIssue) -> None:
        """Build a diagnostic for one invalid generated page.

        Args:
            page: Generated page that could not be transformed.
            issue: Problem found while reading the page.
        """
        super().__init__(f"generated page {issue}: {page}")


def add_clean_url_aliases(site_root: Path) -> None:
    """Create one ``.html`` alias beside each nested directory index.

    Args:
        site_root: Root directory of the generated documentation site.

    Raises:
        FileNotFoundError: If ``site_root`` does not exist.
        FileExistsError: If an existing alias differs from its source page.
    """
    root = site_root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(root)

    site_base_path = _normalize_404_base(root)
    for source in sorted(root.rglob("index.html")):
        if source == root / "index.html" or source.parent.name == "404":
            continue
        alias = source.parent.parent / f"{source.parent.name}.html"
        _write_alias(source, alias, site_base_path)


def _write_alias(
    source: Path,
    alias: Path,
    site_base_path: str | None,
) -> None:
    """Create an alias or reject conflicting generated output.

    Args:
        source: Generated directory index page.
        alias: Sibling ``.html`` destination.
        site_base_path: Absolute path for the hosted documentation site.

    Raises:
        FileExistsError: If an existing alias differs from its source page.
    """
    contents = _alias_contents(source, alias, site_base_path)
    try:
        with alias.open("xb") as destination:
            destination.write(contents)
    except FileExistsError:
        if alias.read_bytes() != contents:
            raise FileExistsError(alias) from None


def _normalize_404_base(site_root: Path) -> str | None:
    """Keep the 404 page search and sitemap URLs inside the site path.

    Args:
        site_root: Root directory of the generated documentation site.

    Returns:
        Hosted site path with a trailing slash, if the 404 page defines one.

    Raises:
        _GeneratedPageError: If the generated page has malformed configuration.
    """
    page = site_root / "404.html"
    if not page.is_file():
        return None

    contents = page.read_bytes()
    match, configuration = _load_configuration(contents, page)
    base = configuration.get("base")
    if not isinstance(base, str) or not base.startswith("/"):
        return None
    site_base_path = base if base.endswith("/") else f"{base}/"
    if site_base_path != base:
        configuration["base"] = site_base_path
        page.write_bytes(
            _serialize_configuration(contents, match, configuration)
        )
    return site_base_path


def _alias_contents(
    source: Path,
    alias: Path,
    site_base_path: str | None,
) -> bytes:
    """Add a base URL so relative links keep working on the alias route.

    Args:
        source: Generated directory index page.
        alias: Sibling ``.html`` destination.
        site_base_path: Absolute path for the hosted documentation site.

    Returns:
        Page contents with a base URL for the directory page.

    Raises:
        _GeneratedPageError: If the generated page has no HTML head element.
    """
    contents = source.read_bytes()
    if site_base_path is not None:
        match, configuration = _load_configuration(contents, source)
        configuration["base"] = site_base_path
        contents = _serialize_configuration(contents, match, configuration)

    head = b"<head>"
    head_start = contents.find(head)
    if head_start < 0:
        raise _GeneratedPageError(source, _GeneratedPageIssue.MISSING_HEAD)

    relative_directory = source.parent.relative_to(alias.parent).as_posix()
    base_element = f'<base href="./{relative_directory}/">'.encode()
    head_end = head_start + len(head)
    return (
        contents[:head_end]
        + b"\n  "
        + base_element
        + b"\n"
        + contents[head_end:]
    )


def _load_configuration(
    contents: bytes,
    page: Path,
) -> tuple[re.Match[bytes], dict[str, object]]:
    """Read the generated page's embedded Zensical configuration.

    Args:
        contents: Generated HTML page contents.
        page: Page path used in validation errors.

    Returns:
        Configuration script match and parsed mapping.

    Raises:
        _GeneratedPageError: If the generated page configuration is malformed.
    """
    match = CONFIG_SCRIPT.search(contents)
    if match is None:
        raise _GeneratedPageError(page, _GeneratedPageIssue.MISSING_CONFIG)
    try:
        parsed: object = json.loads(match.group(2))
    except json.JSONDecodeError as exc:
        raise _GeneratedPageError(
            page,
            _GeneratedPageIssue.INVALID_CONFIG,
        ) from exc
    if not isinstance(parsed, dict) or not all(
        isinstance(key, str) for key in parsed
    ):
        raise _GeneratedPageError(page, _GeneratedPageIssue.CONFIG_NOT_OBJECT)
    return match, cast("dict[str, object]", parsed)


def _serialize_configuration(
    contents: bytes,
    match: re.Match[bytes],
    configuration: dict[str, object],
) -> bytes:
    """Replace the embedded Zensical configuration in a generated page.

    Args:
        contents: Generated HTML page contents.
        match: Configuration script location within the page.
        configuration: Updated configuration object.

    Returns:
        Page contents containing the serialized configuration.
    """
    serialized = json.dumps(configuration, separators=(",", ":")).encode()
    return contents[: match.start(2)] + serialized + contents[match.end(2) :]


def main() -> int:
    """Create aliases in the selected site directory.

    Returns:
        Zero after aliases are written.
    """
    parser = argparse.ArgumentParser(
        description="Create aliases for the generated documentation site."
    )
    parser.add_argument(
        "site_directory",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[1] / "site",
    )
    arguments = parser.parse_args()
    add_clean_url_aliases(arguments.site_directory)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
