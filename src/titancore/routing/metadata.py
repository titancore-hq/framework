"""Normalize composed route paths and names.

Groups and route definitions use the same separator rules.
"""


def join_path(prefix: str, path: str) -> str:
    """Join a group prefix and a route path.

    An empty or root child leaves a nonempty prefix unchanged.
    """
    if not prefix:
        return path
    if not path.strip("/"):
        return prefix
    return f"{prefix.rstrip('/')}/{path.lstrip('/')}"


def join_name(prefix: str, name: str) -> str:
    """Join two route names using one dot where they meet.

    Either component may be empty.
    """
    if not name:
        return prefix
    if not prefix:
        return name
    return prefix.rstrip(".") + "." + name.strip(".")


__all__ = ["join_name", "join_path"]
