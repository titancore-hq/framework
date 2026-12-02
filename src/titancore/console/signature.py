"""Map expressive command declarations to native argparse definitions.

Argparse retains argument validation, usage errors and help rendering.
"""

import re
from argparse import ArgumentParser


def configure_signature(parser: ArgumentParser, signature: str) -> None:
    """Declare positional arguments and options using familiar braces.

    Args:
        parser: Native command parser.
        signature: Command name followed by argument or option declarations.
    """
    _name, _separator, declarations = signature.partition(" ")
    if re.sub(r"\{[^{}]+\}", "", declarations).strip():
        message = "Malformed command signature."
        raise ValueError(message)
    for declaration in re.findall(r"\{([^{}]+)\}", declarations):
        field, _separator, description = declaration.partition(" : ")
        token, separator, default = field.strip().partition("=")
        if token.startswith("--"):
            flags = [
                f"-{'-' if len(name) > 1 else ''}{name}"
                for name in token[2:].split("|")
            ]
            if separator and default == "*":
                parser.add_argument(
                    *flags,
                    action="append",
                    default=[],
                    help=description or None,
                )
            elif separator:
                parser.add_argument(
                    *flags, default=default or None, help=description or None
                )
            else:
                parser.add_argument(
                    *flags, action="store_true", help=description or None
                )
        else:
            optional = token.rstrip("*").endswith("?") or bool(separator)
            nargs: str | None = "?" if optional else None
            if token.endswith("*"):
                nargs = "*" if optional else "+"
            parser.add_argument(
                token.rstrip("?*"),
                nargs=nargs,
                default=default if separator else None,
                help=description or None,
            )


__all__ = ["configure_signature"]
