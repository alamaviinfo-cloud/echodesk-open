"""Suggested roles over HTTP (`apps.rbac.suggested_roles`).

`GET /rbac/charities/{id}/suggested-roles` lists what the organization is offered now (module on) and whether a role of
that name exists; `POST …/suggested-roles/{key}` creates it, unassigned, in that organization. The grant rules decide
who may: owners, and others only below their level holding every permission in it.
"""

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from apps.rbac import suggested_roles
from apps.rbac.grants import RoleChangeRefused

from .schemas import RoleOut, SuggestedRoleOut

router = APIRouter(tags=["rbac"])


def _list_sync(charity_id) -> list[SuggestedRoleOut]:
    listed = []
    for entry in suggested_roles.offered_for(charity_id):
        existing = suggested_roles.existing_role(charity_id, entry)
        held = sorted(p.codename for p in existing.permissions.all()) if existing else []
        listed.append(
            SuggestedRoleOut(
                key=entry.key,
                module=entry.module,
                name=entry.role.name,
                description=entry.role.description,
                hierarchy_level=entry.role.hierarchy_level,
                permissions=list(entry.role.permissions),
                role_id=existing.pk if existing else None,
                role_permissions=held,
                matches=existing is not None and set(held) == set(entry.role.permissions),
            )
        )
    return listed


def _create_sync(charity, user, key: str) -> RoleOut:
    return RoleOut.from_role(suggested_roles.create(charity, user, key))


@router.get(
    "/rbac/charities/{charity_id}/suggested-roles",
    response_model=list[SuggestedRoleOut],
    dependencies=[Depends(require_permission("roles.view", "roles.create"))],
)
async def list_suggested_roles(charity=Depends(get_charity_from_path)):
    return await sync_to_async(_list_sync)(charity.id)


@router.post(
    "/rbac/charities/{charity_id}/suggested-roles/{key}",
    response_model=RoleOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("roles.create"))],
)
async def create_suggested_role(key: str, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    try:
        return await sync_to_async(_create_sync)(charity, user, key)
    except RoleChangeRefused as refusal:
        raise HTTPException(status_code=refusal.status_code, detail=refusal.code) from None
