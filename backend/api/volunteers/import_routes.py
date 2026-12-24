"""Volunteer spreadsheet import: template, preview, commit (`volunteers.import`).

The commit takes the file again (with the confirmed mapping) instead of rows
from the preview: sensitive cells never travel back to a browser that may not
see them, and every row is re-checked on the server.
"""

import json

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import ValidationError

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.table_import import reader
from api.table_import.reader import TableError
from api.uploads import accept
from api.utils import content_disposition
from apps.rbac.services import RBACService

from . import importing
from .import_schemas import ImportCommitOut, ImportOptions, ImportPreviewOut

router = APIRouter(
    prefix="/charities/{charity_id}/volunteers/import",
    tags=["volunteers"],
    dependencies=[Depends(require_permission("volunteers.import"))],
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _viewer_sync(user, charity) -> importing.Viewer:
    if RBACService.is_owner(user, charity):
        return importing.Viewer(can_see_sensitive=True, can_view=True, can_edit=True)
    granted = RBACService.get_user_permissions(user, charity)
    return importing.Viewer(
        can_see_sensitive="volunteers.view_sensitive" in granted,
        can_view="volunteers.view" in granted,
        can_edit="volunteers.edit" in granted,
    )


async def _read_upload(file: UploadFile) -> bytes:
    return (await accept(file, reader.UPLOAD_POLICY))["content"]


def _json_form(raw: str | None, error_code: str):
    if raw in (None, ""):
        return None
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=error_code) from exc


def _options(raw: str | None) -> ImportOptions:
    try:
        return ImportOptions.model_validate(_json_form(raw, "error.import.invalid_options") or {})
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="error.import.invalid_options") from exc


async def _run(fn, *args):
    try:
        return await sync_to_async(fn)(*args)
    except TableError as problem:
        raise HTTPException(status_code=problem.status, detail=problem.code) from problem


@router.get("/template.xlsx")
async def import_template():
    return Response(
        content=await sync_to_async(importing.template_bytes)(),
        media_type=XLSX,
        headers={"Content-Disposition": content_disposition("volunteer-import-template.xlsx")},
    )


@router.post("/preview", response_model=ImportPreviewOut)
async def import_preview(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    content = await _read_upload(file)
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    viewer = await sync_to_async(_viewer_sync)(user, charity)
    return await _run(importing.preview_sync, charity, content, file.filename or "", chosen, viewer)


@router.post("/commit", response_model=ImportCommitOut)
async def import_commit(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    options: str | None = Form(None),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    content = await _read_upload(file)
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    settings = _options(options)
    viewer = await sync_to_async(_viewer_sync)(user, charity)
    # Filling in existing volunteers is editing them.
    if settings.on_duplicate == "update_empty" and not viewer.can_edit:
        raise HTTPException(status_code=403, detail="error.auth.permission_denied")
    return await _run(importing.commit_sync, charity, user, content, file.filename or "", chosen, settings.model_dump())
