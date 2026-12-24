"""Orphan files: `/charities/{id}/orphans/…` (module `orphans`), all behind the section lock (`unlock.py`)."""

from datetime import date
from typing import Literal
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.uploads import accept, pipeline
from api.utils import content_disposition
from apps.orphans import choices as c
from apps.orphans import stepup

from . import consents, documents, exports, files, media, org_settings
from .access import OrphanAccess, orphan_access
from .common import domain
from .schemas import (
    ConsentIn,
    DocumentIn,
    DuplicateCheckIn,
    MediaUpdate,
    OrphanCreate,
    OrphanUpdate,
    SettingsIn,
    StatusIn,
    StepUpIn,
    WithdrawIn,
)
from .unlock import UNLOCK_PERMISSIONS

router = APIRouter(prefix="/charities/{charity_id}/orphans", tags=["orphans"])

PROGRAM = Depends(require_permission("orphans.program"))
EDIT = Depends(require_permission("orphans.edit", "orphans.edit_assigned"))
CREATE = Depends(require_permission("orphans.edit"))
DECIDE = Depends(require_permission("orphans.decide"))
IDENTITY = Depends(require_permission("orphans.identity"))
HEALTH = Depends(require_permission("orphans.health"))
SETTINGS = Depends(require_permission("orphans.settings"))
EXPORT = Depends(require_permission("orphans.export"))
# Anyone the lock keeps out of a route they hold.
STEP_UP_HOLDERS = Depends(require_permission(*sorted(UNLOCK_PERMISSIONS)))

DocType = Literal[tuple(c.DocumentType.values)]  # type: ignore[valid-type]
MediaKindIn = Literal[tuple(c.MediaKind.values)]  # type: ignore[valid-type]
DOCUMENT_POLICY = pipeline.Policy(
    pipeline.IMAGES | pipeline.PDF,
    10 * 1024 * 1024,
    too_large=("error.orphans.file_too_large", 413),
    not_allowed=("error.orphans.file_type", 415),
)
IMAGE_POLICY = DOCUMENT_POLICY.but(types=pipeline.IMAGES)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _run(fn, *args, **kwargs):
    return sync_to_async(fn)(*args, **kwargs)


# ── organization-wide ──


@router.get("", dependencies=[PROGRAM])
async def list_files(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    orphan_class: list[str] | None = Query(None),
    status_filter: list[str] | None = Query(None, alias="status"),
    waiting: bool | None = None,
    gender: Literal["male", "female", "other"] | None = None,
    age_min: int | None = Query(None, ge=0, le=30),
    age_max: int | None = Query(None, ge=0, le=30),
    community: str | None = Query(None, max_length=100),
    country: str | None = Query(None, max_length=120),
    source_partner: str | None = Query(None, max_length=200),
    source_period: str | None = Query(None, max_length=100),
    worker: str | None = Query(None, max_length=40),
    missing_documents: bool | None = None,
    q: str | None = Query(None, max_length=100),
    # "key:value" per custom single-choice, multiple-choice or yes/no field (`files._custom_filtered`).
    custom: list[str] | None = Query(None, max_length=10),
    ordering: str | None = Query(None, max_length=20),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=files.PAGE_MAX),
):
    if worker not in (None, "", "me", "none"):
        try:
            worker = UUID(worker)
        except ValueError:
            raise HTTPException(status_code=400, detail="error.orphans.invalid_filter") from None
    filters = {
        "orphan_class": orphan_class,
        "status": status_filter,
        "waiting": waiting,
        "gender": gender,
        "age_min": age_min,
        "age_max": age_max,
        "community": community,
        "country": country,
        "source_partner": source_partner,
        "source_period": source_period,
        "worker": worker,
        "missing_documents": missing_documents,
        "q": q,
        "custom": custom,
        "ordering": ordering,
        "page": page,
        "page_size": page_size,
    }
    return await _run(files.list_sync, charity, access, filters)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[CREATE])
async def create_file(
    data: OrphanCreate,
    response: Response,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """201 with the new file; 200 with the same body when `client_uuid` already made a file (a repeated request)."""
    body, made_now = await _run(files.create_sync, charity, user, access, data.model_dump(exclude_unset=True))
    if not made_now:
        response.status_code = status.HTTP_200_OK
    return body


@router.post("/duplicate-check", dependencies=[CREATE])
async def duplicate_check(
    data: DuplicateCheckIn, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    """Candidates for the same child (same ID number; same household + birth date + similar name)."""
    return {"candidates": await _run(files.duplicate_check_sync, charity, access, data.model_dump())}


@router.get("/settings", dependencies=[Depends(require_permission("orphans.program", "orphans.settings"))])
async def get_settings(charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)):
    return await _run(org_settings.get_sync, charity, access)


@router.put("/settings", dependencies=[SETTINGS])
async def update_settings(
    data: SettingsIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(org_settings.update_sync, charity, user, access, data.model_dump(exclude_unset=True))


@router.get("/open-items", dependencies=[PROGRAM])
async def open_items(charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)):
    """Files with missing / expired / expiring documents or missing consents."""
    return await _run(files.open_items_sync, charity, access)


@router.get("/missing-documents", dependencies=[PROGRAM])
async def missing_documents_list(charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)):
    return await _run(documents.missing_sync, charity, access)


@router.get("/access-log", dependencies=[Depends(require_permission("orphans.program", "orphans.settings"))])
async def access_log(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    orphan_id: UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    return await _run(files.access_log_sync, charity, access, orphan_id, limit)


# ── step-up ──
# These routes pass the section lock: they are how it opens and closes (`apps.orphans.stepup`).


def _step_up(charity, user, data: dict) -> dict:
    with domain():
        return stepup.verify(charity, user, password=data["password"], code=data["code"])


@router.get("/step-up", dependencies=[STEP_UP_HOLDERS])
async def step_up_status(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _run(stepup.status, user, charity.id)


@router.post("/step-up", dependencies=[STEP_UP_HOLDERS])
async def step_up(data: StepUpIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _run(_step_up, charity, user, data.model_dump())


@router.delete("/step-up", status_code=status.HTTP_204_NO_CONTENT, dependencies=[STEP_UP_HOLDERS])
async def step_up_lock(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    await _run(stepup.lock, charity, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/export.xlsx", dependencies=[EXPORT])
async def export_list(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    include_identity: bool = False,
    reason: str = Query("", max_length=300),
):
    content = await _run(exports.export_sync, charity, access, include_identity=include_identity, reason=reason)
    return Response(
        content=content,
        media_type=XLSX,
        headers={"Content-Disposition": content_disposition(f"child-files-{date.today().isoformat()}.xlsx")},
    )


# ── one file ──


@router.get("/{orphan_id}", dependencies=[PROGRAM])
async def get_file(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(files.detail_sync, charity, access, orphan_id)


@router.patch("/{orphan_id}", dependencies=[EDIT])
async def update_file(
    orphan_id: UUID,
    data: OrphanUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(files.update_sync, charity, user, access, orphan_id, data.model_dump(exclude_unset=True))


@router.delete("/{orphan_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[CREATE])
async def delete_file(
    orphan_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """Only a candidate (or not eligible) file: 409 `error.orphans.not_deletable` otherwise."""
    await _run(files.delete_sync, charity, user, access, orphan_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{orphan_id}/status", dependencies=[DECIDE])
async def change_status(
    orphan_id: UUID,
    data: StatusIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(files.status_sync, charity, user, access, orphan_id, data.model_dump())


@router.post("/{orphan_id}/identity", dependencies=[IDENTITY])
async def open_identity(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    """The identity fields; every open in the access log."""
    return await _run(files.identity_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/health", dependencies=[HEALTH])
async def open_health(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    """The health fields; every open in the access log."""
    return await _run(files.health_sync, charity, access, orphan_id)


@router.get("/{orphan_id}/history", dependencies=[PROGRAM])
async def file_history(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(files.books_sync, charity, access, orphan_id)


# ── documents ──


@router.get("/{orphan_id}/documents", dependencies=[PROGRAM])
async def list_documents(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(documents.list_sync, charity, access, orphan_id)


@router.put("/{orphan_id}/documents/{doc_type}", dependencies=[EDIT])
async def update_document(
    orphan_id: UUID,
    doc_type: DocType,
    data: DocumentIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(
        documents.update_sync, charity, user, access, orphan_id, doc_type, data.model_dump(exclude_unset=True)
    )


@router.post("/{orphan_id}/documents/{doc_type}/file", dependencies=[EDIT])
async def upload_document(
    orphan_id: UUID,
    doc_type: DocType,
    file: UploadFile = File(...),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    upload = await accept(file, DOCUMENT_POLICY)
    return await _run(documents.attach_sync, charity, user, access, orphan_id, doc_type, upload)


@router.delete("/{orphan_id}/documents/{doc_type}/file", dependencies=[EDIT])
async def remove_document_file(
    orphan_id: UUID,
    doc_type: DocType,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(documents.remove_file_sync, charity, user, access, orphan_id, doc_type)


@router.post("/{orphan_id}/documents/{doc_type}/open", dependencies=[IDENTITY])
async def open_document(
    orphan_id: UUID,
    doc_type: DocType,
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
):
    """A per-viewer link to the file; every open in the access log."""
    return await _run(documents.open_sync, charity, access, orphan_id, doc_type)


# ── images ──


@router.get("/{orphan_id}/media", dependencies=[PROGRAM])
async def list_media(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(media.list_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/media", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def upload_media(
    orphan_id: UUID,
    file: UploadFile = File(...),
    kind: MediaKindIn = Form(...),
    captured_on: date | None = Form(None),
    expires_on: date | None = Form(None),
    consent_id: UUID | None = Form(None),
    note: str = Form("", max_length=300),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    upload = await accept(file, IMAGE_POLICY)
    meta = {"captured_on": captured_on, "expires_on": expires_on, "consent_id": consent_id, "note": note}
    return await _run(media.create_sync, charity, user, access, orphan_id, kind, meta, upload)


@router.patch("/{orphan_id}/media/{media_id}", dependencies=[EDIT])
async def update_media(
    orphan_id: UUID,
    media_id: UUID,
    data: MediaUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(
        media.update_sync, charity, user, access, orphan_id, media_id, data.model_dump(exclude_unset=True)
    )


@router.delete("/{orphan_id}/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[EDIT])
async def delete_media(
    orphan_id: UUID,
    media_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    await _run(media.delete_sync, charity, user, access, orphan_id, media_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── consents ──


@router.get("/{orphan_id}/consents", dependencies=[PROGRAM])
async def list_consents(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(consents.list_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/consents", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def create_consent(
    orphan_id: UUID,
    data: ConsentIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(consents.create_sync, charity, user, access, orphan_id, data.model_dump())


@router.post("/{orphan_id}/consents/{consent_id}/withdraw", dependencies=[EDIT])
async def withdraw_consent(
    orphan_id: UUID,
    consent_id: UUID,
    data: WithdrawIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(consents.withdraw_sync, charity, user, access, orphan_id, consent_id, data.reason)
