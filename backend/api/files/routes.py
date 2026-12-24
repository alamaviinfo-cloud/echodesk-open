"""Routes of the organization's files and folders."""

import json
from datetime import date
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import RedirectResponse

from api.beneficiaries.routes import orphan_children_shield
from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.uploads import accept, pipeline
from apps.rbac.services import RBACService

from . import access as file_access
from . import services
from .schemas import FileBulkIn, FileBulkOut, FileListOut, FileOut, FileUpdate, FolderCreate, FolderOut, FolderUpdate

# The beneficiaries module's shield: files on a child's record only for whoever may see the child.
router = APIRouter(prefix="/charities/{charity_id}", tags=["files"], dependencies=[Depends(orphan_children_shield)])

NOT_FOUND = "error.files.not_found"
MAX_FILE_SIZE = 25 * 1024 * 1024
UPLOAD_POLICY = pipeline.Policy(
    pipeline.DOCUMENTS | pipeline.XML, MAX_FILE_SIZE, too_large=("error.files.too_large", 413)
)


async def file_reader(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """What this person may see in Files (`api/files/access.py`)."""
    return await sync_to_async(file_access.reader_sync)(user, charity)


@router.get("/files", response_model=FileListOut, dependencies=[Depends(require_permission("files.view"))])
async def list_files(
    reader=Depends(file_reader),
    task_id: UUID | None = Query(None),
    volunteer_id: UUID | None = Query(None),
    beneficiary_id: UUID | None = Query(None),
    folder_id: UUID | None = Query(None),
    tag: str | None = Query(None),
    q: str | None = Query(None),
    expiring: bool = Query(False),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    filters = {
        "task_id": task_id,
        "volunteer_id": volunteer_id,
        "beneficiary_id": beneficiary_id,
        "folder_id": folder_id,
        "tag": tag,
        "q": q,
        "expiring": expiring,
        "offset": offset,
        "limit": limit,
    }
    return await services.list_files(reader, filters)


def _parsed_tags(raw: str) -> list[str]:
    """A JSON array, or comma-separated."""
    if not raw:
        return []
    try:
        loaded = json.loads(raw)
    except ValueError:
        return [tag.strip() for tag in raw.split(",") if tag.strip()]
    return [str(tag) for tag in loaded] if isinstance(loaded, list) else []


def _parsed_expiry(raw: str) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise HTTPException(status_code=422, detail="error.files.invalid_expiry") from None


@router.post(
    "/files",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("files.upload"))],
)
async def upload_file(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    reader=Depends(file_reader),
    file: UploadFile = File(...),
    name: str = Form(""),
    tags: str = Form(""),
    note: str = Form(""),
    expires_at: str = Form(""),
    is_sensitive: bool = Form(False),
    folder_id: UUID | None = Form(None),
    task_id: UUID | None = Form(None),
    volunteer_id: UUID | None = Form(None),
    beneficiary_id: UUID | None = Form(None),
):
    upload = await accept(file, UPLOAD_POLICY)
    meta = {
        "name": name,
        "tags": _parsed_tags(tags),
        "note": note,
        "expires_at": _parsed_expiry(expires_at),
        "is_sensitive": is_sensitive,
        "folder_id": folder_id,
        "task_id": task_id,
        "volunteer_id": volunteer_id,
        "beneficiary_id": beneficiary_id,
    }
    return await services.upload_file(charity, user, upload, meta, reader)


@router.patch(
    "/files/{file_id}",
    response_model=FileOut,
    dependencies=[Depends(require_permission("files.edit", "files.upload"))],
)
async def update_file(
    file_id: UUID, data: FileUpdate, charity=Depends(get_charity_from_path), reader=Depends(file_reader)
):
    result = await services.update_file(charity, file_id, data.model_dump(exclude_unset=True), reader)
    if result is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return result


@router.delete(
    "/files/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("files.delete"))],
)
async def delete_file(file_id: UUID, reader=Depends(file_reader)):
    if not await services.soft_delete_file(reader, file_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND)


@router.get("/files/{file_id}/download", dependencies=[Depends(require_permission("files.view"))])
async def download_file(file_id: UUID, reader=Depends(file_reader)):
    url = await services.download_url(reader, file_id)
    if not url:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return RedirectResponse(url)


@router.post("/files/bulk", response_model=FileBulkOut)
async def bulk_files(
    data: FileBulkIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    reader=Depends(file_reader),
):
    """Delete, move or tag many files in one request (multi-select in the file list)."""
    needed = "files.delete" if data.action == "delete" else "files.edit"
    allowed = await sync_to_async(RBACService.is_owner)(user, charity) or await sync_to_async(
        RBACService.has_permission
    )(user, charity, needed)
    if not allowed:
        raise HTTPException(status_code=403, detail="error.auth.permission_denied")
    if data.action == "tag" and not data.tags:
        raise HTTPException(status_code=422, detail="error.files.tags_required")
    return await services.bulk_files(charity, reader, data.ids, data.action, data.folder_id, data.tags)


# ── Folders ──


@router.get("/folders/tree", response_model=list[FolderOut], dependencies=[Depends(require_permission("files.view"))])
async def get_folder_tree(charity=Depends(get_charity_from_path)):
    return await services.folder_tree(charity)


@router.post(
    "/folders",
    response_model=FolderOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("files.upload", "files.edit"))],
)
async def create_folder(data: FolderCreate, charity=Depends(get_charity_from_path), reader=Depends(file_reader)):
    return await services.create_folder(charity, data.model_dump(), reader)


@router.patch(
    "/folders/{folder_id}", response_model=FolderOut, dependencies=[Depends(require_permission("files.edit"))]
)
async def rename_folder(
    folder_id: UUID, data: FolderUpdate, charity=Depends(get_charity_from_path), reader=Depends(file_reader)
):
    return await services.rename_folder(charity, folder_id, data.name, reader)


@router.delete(
    "/folders/{folder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("files.delete", "files.edit"))],
)
async def delete_folder(folder_id: UUID, reader=Depends(file_reader)):
    await services.delete_folder(folder_id, reader)
