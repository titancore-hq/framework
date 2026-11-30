"""Create legacy clean URL aliases for generated directory pages.

Directory index files provide slash URLs. Sibling HTML files preserve the
extensionless and ``.html`` routes already used by the documentation.
"""

from __future__ import annotations

import argparse
from pathlib import Path

__all__ = ["add_clean_url_aliases", "main"]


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

    for source in sorted(root.rglob("index.html")):
        if source == root / "index.html" or source.parent.name == "404":
            continue
        alias = source.parent.parent / f"{source.parent.name}.html"
        _write_alias(source, alias)


def _write_alias(source: Path, alias: Path) -> None:
    """Create an alias or reject conflicting generated output.

    Args:
        source: Generated directory index page.
        alias: Sibling ``.html`` destination.

    Raises:
        FileExistsError: If an existing alias differs from its source page.
    """
    contents = source.read_bytes()
    try:
        with alias.open("xb") as destination:
            destination.write(contents)
    except FileExistsError:
        if alias.read_bytes() != contents:
            raise FileExistsError(alias) from None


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
