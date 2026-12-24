from uuid import UUID

from asgiref.sync import sync_to_async
from django.db import IntegrityError
from django.db.models import Count
from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_charity_from_path, get_current_user, require_membership, require_permission
from apps.rbac.grants import RoleChangeRefused
from apps.rbac.models import Permission, Role
from apps.rbac.services import RBACService
from apps.tenants.models import Membership

from .my_permissions import my_permissions_sync
from .schemas import (
    PermissionOut,
    RoleAssignRequest,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    UserPermissionsOut,
)

router = APIRouter(prefix="/rbac", tags=["rbac"])

NAME_TAKEN = "error.role.name_taken"


def _write_role_sync(write, *args, **kwargs) -> RoleOut:
    """A role write and its answer; a refusal or a name the organization already uses becomes an HTTP error."""
    try:
        role = write(*args, **kwargs)
        return RoleOut.from_role(role, member_count=role.assignments.count())
    except RoleChangeRefused as refusal:
        raise _refused(refusal) from None
    except IntegrityError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NAME_TAKEN) from None


def _refused(refusal: RoleChangeRefused) -> HTTPException:
    return HTTPException(status_code=refusal.status_code, detail=refusal.code)


async def _role_or_404(charity, role_id: UUID) -> Role:
    role = await Role.objects.filter(id=role_id, charity=charity).afirst()
    if not role:
        raise HTTPException(status_code=404, detail="error.role.not_found")
    return role


# ── Permissions (global catalog) ──


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(user=Depends(get_current_user)):
    return [
        PermissionOut(id=p.id, codename=p.codename, name=p.name, category_name=p.category.name)
        async for p in Permission.objects.select_related("category")
    ]


# ── Roles (per charity) ──


@router.get(
    "/charities/{charity_id}/roles",
    response_model=list[RoleOut],
    dependencies=[Depends(require_membership())],
)
async def list_roles(charity=Depends(get_charity_from_path)):
    roles = (
        Role.objects.filter(charity=charity)
        .prefetch_related("permissions")
        .annotate(member_count=Count("assignments", distinct=True))
    )
    return [RoleOut.from_role(role, member_count=role.member_count) async for role in roles]


@router.post(
    "/charities/{charity_id}/roles",
    response_model=RoleOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("roles.create"))],
)
async def create_role(data: RoleCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await sync_to_async(_write_role_sync)(
        RBACService.create_role,
        charity,
        user,
        name=data.name,
        description=data.description,
        hierarchy_level=data.hierarchy_level,
        codenames=data.permission_codenames,
    )


@router.patch(
    "/charities/{charity_id}/roles/{role_id}",
    response_model=RoleOut,
    dependencies=[Depends(require_permission("roles.edit"))],
)
async def update_role(
    role_id: UUID, data: RoleUpdate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    role = await _role_or_404(charity, role_id)
    fields = data.model_dump(exclude_unset=True)
    codenames = fields.pop("permission_codenames", None)
    if role.is_system and set(fields) - {"description"}:
        # System roles: only permissions and description can be changed.
        raise HTTPException(status_code=400, detail="error.role.system_role_restricted")
    return await sync_to_async(_write_role_sync)(
        RBACService.update_role, role, user, fields=fields, codenames=codenames
    )


@router.delete(
    "/charities/{charity_id}/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("roles.delete"))],
)
async def delete_role(role_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    role = await _role_or_404(charity, role_id)
    if role.is_system:
        raise HTTPException(status_code=400, detail="error.role.cannot_delete_system")
    try:
        await sync_to_async(RBACService.delete_role)(role, user)
    except RoleChangeRefused as refusal:
        raise _refused(refusal) from None


# ── Role Assignments ──


async def _membership_or_404(charity, membership_id: UUID) -> Membership:
    membership = (
        await Membership.objects.select_related("charity", "user").filter(id=membership_id, charity=charity).afirst()
    )
    if not membership:
        raise HTTPException(status_code=404, detail="error.membership.not_found")
    return membership


@router.post(
    "/charities/{charity_id}/assign-role",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("roles.assign"))],
)
async def assign_role(data: RoleAssignRequest, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    membership = await _membership_or_404(charity, data.membership_id)
    role = await _role_or_404(charity, data.role_id)
    try:
        assignment = await sync_to_async(RBACService.assign_role)(membership, role, user)
    except RoleChangeRefused as refusal:
        raise _refused(refusal) from None
    return {"status": "assigned", "assignment_id": str(assignment.id)}


@router.post(
    "/charities/{charity_id}/unassign-role",
    dependencies=[Depends(require_permission("roles.assign"))],
)
async def unassign_role(
    data: RoleAssignRequest, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    membership = await _membership_or_404(charity, data.membership_id)
    role = await _role_or_404(charity, data.role_id)
    try:
        await sync_to_async(RBACService.unassign_role)(membership, role, user)
    except RoleChangeRefused as refusal:
        raise _refused(refusal) from None
    return {"status": "unassigned"}


# ── Permission check endpoint ──


@router.get(
    "/charities/{charity_id}/my-permissions",
    response_model=UserPermissionsOut,
    dependencies=[Depends(require_membership())],
)
async def my_permissions(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return UserPermissionsOut(**await sync_to_async(my_permissions_sync)(charity, user))
