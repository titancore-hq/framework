"""Expose resolver-neutral request injection declarations.

The delegated HTTP marker and decorator remain private implementation details.
"""

from __future__ import annotations

import inspect
from typing import (
    TYPE_CHECKING,
    Annotated,
    TypeVar,
    get_origin,
    get_type_hints,
)

from dishka import FromComponent as _FromComponent
from dishka.integrations.fastapi import inject as _inject
from fastapi.params import Depends as _Depends
from fastapi.security import SecurityScopes
from pydantic import TypeAdapter
from pydantic.errors import PydanticSchemaGenerationError
from pydantic.fields import FieldInfo
from starlette.background import BackgroundTasks
from starlette.requests import HTTPConnection
from starlette.responses import Response as BaseResponse

if TYPE_CHECKING:
    from collections.abc import Callable

T = TypeVar("T")
FromContainer = Annotated[T, _FromComponent()]


def inject[**P, ResultT](
    endpoint: Callable[P, ResultT],
) -> Callable[P, ResultT]:
    """Resolve annotated parameters through the active HTTP request scope.

    FastAPI retains the endpoint signature and request parsing.
    """
    hints: dict[str, object] = get_type_hints(endpoint, include_extras=True)
    for name, parameter in inspect.signature(endpoint).parameters.items():
        if isinstance(parameter.default, (FieldInfo, _Depends)):
            continue
        hint = hints.get(name)
        if _is_service(hint):
            # Runtime service types become private native dependency metadata.
            hints[name] = Annotated[
                hint,  # pyright: ignore[reportInvalidTypeForm]
                _FromComponent(),
            ]
    endpoint.__annotations__ = hints
    return _inject(endpoint)


def _is_service(hint: object) -> bool:
    """Distinguish opaque service classes from native HTTP input schemas.

    Args:
        hint: Resolved endpoint parameter annotation.

    Returns:
        Whether the existing resolver should supply this parameter.
    """
    if get_origin(hint) is Annotated or not inspect.isclass(hint):
        return False
    if issubclass(
        hint, (HTTPConnection, BaseResponse, BackgroundTasks, SecurityScopes)
    ):
        return False
    try:
        TypeAdapter(hint)
    except PydanticSchemaGenerationError:
        return True
    return False


__all__ = ["FromContainer", "inject"]
