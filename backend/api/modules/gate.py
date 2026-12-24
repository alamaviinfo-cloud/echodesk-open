"""The gate in front of every request to one organization. It runs as an app-wide FastAPI dependency.

A caller without a valid sign-in gets 401 first, before the organization is looked up, so no answer tells an anonymous
caller whether an id exists. A blocked organization answers 403 everywhere except the few reads the app needs to say so.
A module that is off answers 403.
"""

import re
from uuid import UUID

from fastapi import HTTPException, Request, status

from apps.modules import gate as access_state
from apps.modules.catalog import module_for_segment

CHARITY_SUSPENDED = "error.platform.charity_suspended"
MODULE_DISABLED = "error.platform.module_disabled"

_CHARITY_PATH = re.compile(r"/charities/(?P<charity_id>[^/]+)(?:/(?P<segment>[^/]+))?")
# Reads that stay open while the organization is blocked: the app must open to say why it is closed.
_BLOCKED_READABLE_SEGMENTS = frozenset({"", "bootstrap"})
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def route_requires_sign_in(route) -> bool:
    """Whether the route resolves the signed-in user anywhere in its dependency tree."""
    cached = getattr(route, "_requires_sign_in", None)
    if cached is not None:
        return cached
    from api.dependencies import get_current_user

    found = False
    stack = list(getattr(getattr(route, "dependant", None), "dependencies", ()))
    while stack and not found:
        dependency = stack.pop()
        found = dependency.call is get_current_user
        stack.extend(dependency.dependencies)
    if route is not None:
        route._requires_sign_in = found
    return found


async def _refuse_anonymous(request: Request) -> None:
    from api.auth.services import decode_token
    from api.dependencies import INVALID_CREDENTIALS, oauth2_scheme

    if not route_requires_sign_in(request.scope.get("route")):
        return
    token = await oauth2_scheme(request)  # no bearer token: FastAPI's own 401
    if decode_token(token) is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS,
            headers={"WWW-Authenticate": "Bearer"},
        )


def ensure_module_sync(charity_id, module: str) -> None:
    """The same check for code that reaches a module without its own path (public links, background jobs)."""
    access = access_state.charity_access_sync(charity_id)
    if access.blocked:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CHARITY_SUSPENDED)
    if module not in access.modules:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=MODULE_DISABLED)


def _uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


async def platform_gate(request: Request) -> None:
    match = _CHARITY_PATH.search(request.scope.get("path", ""))
    if not match:
        return
    await _refuse_anonymous(request)
    # Parsed the way the routes parse it: an id written without dashes must not slip past the gate.
    charity_id = _uuid(match["charity_id"])
    if charity_id is None:
        return  # the route's own validation answers 422
    access = await access_state.charity_access(charity_id)
    if not access.exists:
        return  # the route's own lookup answers 404
    segment = match["segment"] or ""
    if access.blocked and not (segment in _BLOCKED_READABLE_SEGMENTS and request.method in _SAFE_METHODS):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CHARITY_SUSPENDED)
    module = module_for_segment(segment)
    if module and module not in access.modules:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=MODULE_DISABLED)
