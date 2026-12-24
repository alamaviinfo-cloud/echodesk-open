"""Photo import: `/charities/{id}/orphans/photo-import/…`.

Under the `orphans` path segment, so the module gate and the section lock are the orphan module's. A person needs one
of the import permissions or `orphans.settings`, and each service checks the exact rule for what it does (`access.py`).
Every upload reads its files through `api.uploads.accept` first (virus scan, type sniffing, EXIF and GPS removed),
before anything else is looked at.
"""

import asyncio
from typing import Literal
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.orphans.unlock import SECTION_LOCK
from api.uploads import Policy, accept, pipeline
from apps.photo_import.conf import settings

from . import drafts, pages
from .access import Caller, caller_sync
from .limits import TOO_MANY_PAGES

router = APIRouter(
    prefix="/charities/{charity_id}/orphans/photo-import",
    tags=["photo-import"],
    dependencies=[
        Depends(require_permission("orphans.import", "assessments.manage", "orphans.settings")),
        SECTION_LOCK,
    ],
)

UPLOAD_TOO_LARGE = "error.photo_import.upload_too_large"
UPLOAD_POLICY = Policy(types=pipeline.IMAGES | pipeline.PDF, max_bytes=settings.max_file_mb * pipeline.MB)


async def current_caller(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> Caller:
    return await sync_to_async(caller_sync)(user, charity)


class SettingsIn(BaseModel):
    enabled: bool


class FieldIn(BaseModel):
    key: str = Field(..., max_length=60)
    value: str = Field("", max_length=2000)
    confirmed: bool = False


class GroupIn(BaseModel):
    id: str | None = Field(None, max_length=20)
    kind: Literal["household", "member", "child", "document"]
    fields: list[FieldIn] = Field(default_factory=list, max_length=120)


class DraftPatch(BaseModel):
    groups: list[GroupIn] = Field(..., max_length=150)


class ApproveIn(BaseModel):
    on_duplicate: Literal["skip", "create"] = "skip"


@router.get("/status")
async def photo_import_status(charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)):
    return await sync_to_async(drafts.status_sync)(charity, caller)


@router.put("/settings")
async def photo_import_settings(
    body: SettingsIn, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)
):
    return await sync_to_async(drafts.set_enabled_sync)(charity, caller, body.enabled)


def _page_counts(uploads: list[dict]) -> list[int]:
    return [
        pages.pdf_page_count(upload["content"]) if upload["content_type"] == "application/pdf" else 1
        for upload in uploads
    ]


def _prepare_all(uploads: list[dict]) -> list[list[pages.PreparedPage]]:
    return [pages.prepare(upload, settings.pages_per_upload) for upload in uploads]


def pages_of_sync(uploads: list[dict]) -> list[list[pages.PreparedPage]]:
    """The checked files as pages, at most one upload's."""
    try:
        if sum(_page_counts(uploads)) > settings.pages_per_upload:
            raise HTTPException(status_code=413, detail=TOO_MANY_PAGES)
        return _prepare_all(uploads)
    except pages.PageRefused as refused:
        raise HTTPException(status_code=refused.status, detail=refused.code) from None


@router.post("/uploads", status_code=202)
async def upload_photos(
    files: list[UploadFile] = File(...),
    mode: str = Form(...),
    groups: str | None = Form(None),
    round_id: UUID | None = Form(None),
    orphan_id: UUID | None = Form(None),
    doc_type: str | None = Form(None),
    charity=Depends(get_charity_from_path),
    caller: Caller = Depends(current_caller),
):
    if len(files) > settings.pages_per_upload:
        raise HTTPException(status_code=413, detail=TOO_MANY_PAGES)
    if sum(file.size or 0 for file in files) > settings.max_upload_mb * pipeline.MB:
        raise HTTPException(status_code=413, detail=UPLOAD_TOO_LARGE)
    # The pipeline first: nothing is looked at, or stored, before the scan and the re-encode, so the mode and the
    # switch are checked after it.
    uploads = [await accept(file, UPLOAD_POLICY) for file in files]
    plan = await sync_to_async(drafts.plan_upload_sync)(
        charity, caller, mode, groups, len(uploads), round_id, orphan_id, doc_type or ""
    )
    prepared = await asyncio.to_thread(pages_of_sync, uploads)
    return await sync_to_async(drafts.save_upload_sync)(charity, caller, plan, prepared)


@router.get("/drafts")
async def list_drafts(
    status: str | None = Query(None, max_length=10),
    mode: str | None = Query(None, max_length=10),
    charity=Depends(get_charity_from_path),
    caller: Caller = Depends(current_caller),
):
    return await sync_to_async(drafts.list_sync)(charity, caller, status, mode)


@router.get("/drafts/{draft_id}")
async def get_draft(draft_id: UUID, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)):
    return await sync_to_async(drafts.detail_sync)(charity, caller, draft_id)


@router.patch("/drafts/{draft_id}")
async def patch_draft(
    draft_id: UUID, body: DraftPatch, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)
):
    groups = [group.model_dump() for group in body.groups]
    return await sync_to_async(drafts.patch_sync)(charity, caller, draft_id, groups)


@router.post("/drafts/{draft_id}/approve")
async def approve_draft(
    draft_id: UUID,
    body: ApproveIn | None = None,
    charity=Depends(get_charity_from_path),
    caller: Caller = Depends(current_caller),
):
    on_duplicate = body.on_duplicate if body is not None else "skip"
    return await sync_to_async(drafts.approve_sync)(charity, caller, draft_id, on_duplicate)


@router.post("/drafts/{draft_id}/reject")
async def reject_draft(
    draft_id: UUID, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)
):
    return await sync_to_async(drafts.reject_sync)(charity, caller, draft_id)


@router.delete("/drafts/{draft_id}", status_code=204)
async def delete_draft(
    draft_id: UUID, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)
):
    await sync_to_async(drafts.delete_sync)(charity, caller, draft_id)
    return Response(status_code=204)


@router.post("/drafts/{draft_id}/retry")
async def retry_draft(draft_id: UUID, charity=Depends(get_charity_from_path), caller: Caller = Depends(current_caller)):
    return await sync_to_async(drafts.retry_sync)(charity, caller, draft_id)


@router.get("/access-log")
async def access_log(
    limit: int = Query(100, ge=1, le=500),
    before_id: int | None = Query(None, ge=1),
    charity=Depends(get_charity_from_path),
    caller: Caller = Depends(current_caller),
):
    return await sync_to_async(drafts.access_log_sync)(charity, caller, limit, before_id)
