"""Orphan spreadsheet import: template, preview, commit (dry run or for real), batches, rollback (`orphans.import`).

The commit takes the file again (with the confirmed mapping) instead of rows from the preview: identity cells never
travel back to a browser, and every row is re-checked on the server.
"""

import json
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ValidationError

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.table_import import reader
from api.table_import.reader import TableError
from api.uploads import accept
from api.utils import content_disposition

from . import importing
from .access import OrphanAccess, orphan_access

router = APIRouter(
    prefix="/charities/{charity_id}/orphans",
    tags=["orphans"],
    dependencies=[Depends(require_permission("orphans.import"))],
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ImportOptions(BaseModel):
    dry_run: bool = True
    # skip: duplicates are left out; create: imported anyway (the person looked at them).
    on_duplicate: str = "skip"
    # skip: a row naming an existing file (legacy code) is a duplicate, as before; update: it fills that file's empty
    # or different values from the row's non-empty cells (never blanks one).
    on_existing: str = "skip"


def _json_form(raw: str | None, error_code: str):
    if raw in (None, ""):
        return None
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=error_code) from exc


def _options(raw: str | None) -> dict:
    try:
        options = ImportOptions.model_validate(_json_form(raw, "error.import.invalid_options") or {})
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="error.import.invalid_options") from exc
    if options.on_duplicate not in ("skip", "create") or options.on_existing not in ("skip", "update"):
        raise HTTPException(status_code=400, detail="error.import.invalid_options")
    return options.model_dump()


async def _run(fn, *args):
    try:
        return await sync_to_async(fn)(*args)
    except TableError as problem:
        raise HTTPException(status_code=problem.status, detail=problem.code) from problem


def _require_program(access: OrphanAccess) -> None:
    access.require_full()
    access.require("edit")


@router.get("/import/template.xlsx")
async def import_template(charity=Depends(get_charity_from_path)):
    return Response(
        content=await sync_to_async(importing.template_bytes)(charity),
        media_type=XLSX,
        headers={"Content-Disposition": content_disposition("child-file-import-template.xlsx")},
    )


@router.post("/import/preview")
async def import_preview(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    options: str | None = Form(None),
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
):
    _require_program(access)
    content = (await accept(file, reader.UPLOAD_POLICY))["content"]
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    return await _run(importing.preview_sync, charity, access, content, file.filename or "", chosen, _options(options))


@router.post("/import/commit")
async def import_commit(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    options: str | None = Form(None),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    _require_program(access)
    content = (await accept(file, reader.UPLOAD_POLICY))["content"]
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    return await _run(
        importing.commit_sync, charity, user, access, content, file.filename or "", chosen, _options(options)
    )


@router.get("/imports")
async def list_imports(charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)):
    _require_program(access)
    return await sync_to_async(importing.batches_sync)(charity)


@router.post("/imports/{import_id}/rollback")
async def rollback_import(
    import_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    _require_program(access)
    return await sync_to_async(importing.rollback_sync)(charity, user, import_id)
