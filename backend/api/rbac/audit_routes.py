"""The access history: who changed which role, permission or membership, and when."""

from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.dependencies import get_charity_from_path, get_current_user, require_membership
from apps.rbac.models import AuditLog
from apps.rbac.services import RBACService
from apps.tenants.models import Membership

from .schemas import AuditEntryOut

router = APIRouter(tags=["rbac"])

# Other people's access history (who suspended, removed or re-roled whom) is for those who manage the team;
# `roles.view` alone reads only one's own rows.
READERS = ("roles.assign", "members.manage")


def _display_name(user) -> str:
    # Not `full_name`: it falls back to the e-mail, and a removed member's address has no place in the history.
    return f"{user.first_name} {user.last_name}".strip() if user else ""


def _entry(row: AuditLog) -> AuditEntryOut:
    return AuditEntryOut(
        id=row.id,
        action=row.action,
        created_at=row.created_at,
        actor_id=row.actor_id,
        actor_name=row.actor.full_name if row.actor else "",
        target_user_id=row.target_user_id,
        target_name=_display_name(row.target_user),
        role_id=row.target_role_id,
        role_name=row.target_role.name if row.target_role else row.details.get("role_name", ""),
        permissions=row.details.get("permissions", []),
    )


def _history_sync(charity, user, membership_id: UUID | None, offset: int, limit: int) -> list[AuditEntryOut]:
    rows = AuditLog.objects.filter(charity=charity).select_related("actor", "target_user", "target_role")
    member = Membership.objects.filter(id=membership_id, charity=charity).first() if membership_id else None
    everyone = RBACService.is_owner(user, charity) or RBACService.has_any_permission(user, charity, list(READERS))
    # Access first, so nobody learns from a 404 which ids exist.
    if not everyone and (member is None or member.user_id != user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="error.auth.permission_denied")
    if membership_id is not None:
        if member is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="error.membership.not_found")
        rows = rows.filter(target_user_id=member.user_id)
    return [_entry(row) for row in rows.order_by("-created_at", "-id")[offset : offset + limit]]


@router.get(
    "/rbac/charities/{charity_id}/audit",
    response_model=list[AuditEntryOut],
    dependencies=[Depends(require_membership())],
)
async def access_history(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    membership_id: UUID | None = None,
    offset: int = Query(0, ge=0, le=100_000),
    limit: int = Query(50, ge=1, le=200),
):
    """Role and membership changes, newest first: the organization's or anyone's for the owner, `roles.assign` or
    `members.manage`; otherwise only one's own (`membership_id`). A page shorter than `limit` is the last."""
    return await sync_to_async(_history_sync)(charity, user, membership_id, offset, limit)
