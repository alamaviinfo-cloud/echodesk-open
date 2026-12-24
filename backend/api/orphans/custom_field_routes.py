"""The organization's own orphan fields: `/charities/{id}/orphans/custom-fields`. Read with `orphans.program` or
`orphans.settings` (the file screen draws its fields from it), changed with `orphans.settings`."""

from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, status

from api.dependencies import get_charity_from_path, get_current_user, require_permission

from . import custom_field_defs as defs
from .access import OrphanAccess, orphan_access
from .schemas import CustomFieldIn, CustomFieldOrderIn, CustomFieldPatch

router = APIRouter(prefix="/charities/{charity_id}/orphans/custom-fields", tags=["orphans"])

READ = Depends(require_permission("orphans.program", "orphans.settings"))
SETTINGS = Depends(require_permission("orphans.settings"))


@router.get("", dependencies=[READ])
async def list_fields(charity=Depends(get_charity_from_path), counts: bool = False):
    return await sync_to_async(defs.list_sync)(charity, include_retired=True, counts=counts)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[SETTINGS])
async def create_field(body: CustomFieldIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await sync_to_async(defs.create_sync)(charity, user, body.model_dump())


@router.put("/order", dependencies=[SETTINGS])
async def reorder_fields(body: CustomFieldOrderIn, charity=Depends(get_charity_from_path)):
    return await sync_to_async(defs.reorder_sync)(charity, body.ids)


@router.patch("/{field_id}", dependencies=[SETTINGS])
async def update_field(
    field_id: UUID,
    body: CustomFieldPatch,
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
):
    return await sync_to_async(defs.update_sync)(
        charity, body.model_dump(exclude_unset=True), field_id, sees_identity=access.sees_identity
    )


@router.delete("/{field_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[SETTINGS])
async def delete_field(field_id: UUID, charity=Depends(get_charity_from_path)):
    await sync_to_async(defs.delete_sync)(charity, field_id)
