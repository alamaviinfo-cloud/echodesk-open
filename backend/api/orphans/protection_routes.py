"""The sealed protection track — `/charities/{id}/orphans/protection/…`.

Every route needs `orphans.protection`; anyone else gets the identical 403 of the permission check, whether a record
exists or not. Included before the file routes (`/orphans/protection` is not a file id).
"""

from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, Query, status

from api.dependencies import get_charity_from_path, get_current_user, require_permission

from . import protection
from .access import OrphanAccess, orphan_access
from .schemas import CloseConcernIn, ConcernIn, ConcernUpdate, FollowUpIn

router = APIRouter(
    prefix="/charities/{charity_id}/orphans/protection",
    tags=["orphans"],
    dependencies=[Depends(require_permission("orphans.protection"))],
)


def _run(fn, *args, **kwargs):
    return sync_to_async(fn)(*args, **kwargs)


@router.get("")
async def list_concerns(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
    concern_status: str | None = Query(None, alias="status", pattern="^(draft|open|closed)$"),
):
    return await _run(protection.list_sync, charity, user, access, concern_status)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_concern(
    data: ConcernIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(protection.create_sync, charity, user, access, data.model_dump())


@router.get("/access-log")
async def protection_access_log(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    concern_id: UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    return await _run(protection.access_log_sync, charity, access, concern_id, limit)


@router.get("/{concern_id}")
async def get_concern(
    concern_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(protection.detail_sync, charity, user, access, concern_id)


@router.patch("/{concern_id}")
async def update_concern(
    concern_id: UUID,
    data: ConcernUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(protection.update_sync, charity, user, access, concern_id, data.model_dump(exclude_unset=True))


@router.post("/{concern_id}/follow-ups", status_code=status.HTTP_201_CREATED)
async def add_follow_up(
    concern_id: UUID,
    data: FollowUpIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(protection.follow_up_sync, charity, user, access, concern_id, data.model_dump())


@router.post("/{concern_id}/close")
async def close_concern(
    concern_id: UUID,
    data: CloseConcernIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """Needs `reported_to_ministry` (yes / no) and `ministry_report_reason` either way."""
    return await _run(protection.close_sync, charity, user, access, concern_id, data.model_dump())


@router.post("/{concern_id}/reopen")
async def reopen_concern(
    concern_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(protection.reopen_sync, charity, user, access, concern_id)
