from typing import TypeAlias
from uuid import UUID

from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from fastapi import Depends, HTTPException, Path, Request, status
from fastapi.security import OAuth2PasswordBearer

from api.auth.services import decode_token, is_current
from apps.common import session
from apps.history import context as change_context

USER_MODEL = get_user_model()
User: TypeAlias = USER_MODEL

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")
INVALID_CREDENTIALS = "error.auth.invalid_credentials"


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """The person behind the request. Only their own access token opens the API: `decode_token` refuses refresh tokens
    and any token whose claims are not exactly those of a sign-in."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=INVALID_CREDENTIALS,
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_token(token)
    if payload is None:
        raise credentials_exception
    user = await USER_MODEL.objects.filter(id=payload.sub).afirst()
    if user is None or not is_current(payload, user):
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="error.auth.account_inactive")
    change_context.set_actor(user.id)
    session.set_current(str(payload.fam))
    return user


async def is_admin(user: User = Depends(get_current_user)) -> User:
    """The platform admin (Django superuser). It opens platform routes only, never an organization's own records."""
    if not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="error.auth.not_admin",
        )
    return user


async def get_charity_from_path(charity_id: UUID = Path(...)):
    from apps.tenants.models import Charity

    charity = await Charity.objects.select_related("base_currency").filter(id=charity_id).afirst()
    if not charity:
        raise HTTPException(status_code=404, detail="error.charity.not_found")
    return charity


async def _is_active_member(user, charity) -> bool:
    from apps.tenants.models import Membership

    return await Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).aexists()


def require_permission(*codenames: str, otherwise=None):
    """
    FastAPI dependency factory that checks if the current user has
    ANY of the given permissions within the charity from the URL path.

    Usage:
        @router.post("/charities/{charity_id}/roles",
                      dependencies=[Depends(require_permission("roles.create"))])

        # or multiple — user needs at least one:
        @router.get("/charities/{charity_id}/volunteers",
                     dependencies=[Depends(require_permission("volunteers.view", "volunteers.export"))])

    `otherwise` (charity, user, path parameters; sync): asked only of an active member without the permission, it may let
    this one request through. The route still names the permission it is about.
    """

    async def _check(
        request: Request,
        charity=Depends(get_charity_from_path),
        user=Depends(get_current_user),
    ):
        from api.tenants.activity import touch_membership
        from apps.rbac.services import RBACService

        is_owner = await sync_to_async(RBACService.is_owner)(user, charity)
        if is_owner:
            await touch_membership(user.id, charity.id)
            return  # owners bypass all permission checks

        has_perm = await sync_to_async(RBACService.has_any_permission)(user, charity, list(codenames))
        if not has_perm and otherwise is not None and await _is_active_member(user, charity):
            has_perm = await sync_to_async(otherwise)(charity, user, request.path_params)
        if not has_perm:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="error.auth.permission_denied",
            )
        await touch_membership(user.id, charity.id)

    return _check


def require_membership():
    """Checks that the current user is an active member of the charity."""

    async def _check(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
        from api.tenants.activity import touch_membership

        if not await _is_active_member(user, charity):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="error.auth.not_member")
        await touch_membership(user.id, charity.id)

    return _check
