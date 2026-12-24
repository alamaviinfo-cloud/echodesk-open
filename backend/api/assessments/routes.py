"""Household assessment API: rounds, assessments (versions, roster decisions), the phone's offline sync, the needs map,
export, table import with rollback."""

import json
import logging
import traceback
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db import IntegrityError, InterfaceError, OperationalError
from django.db.models import prefetch_related_objects
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from fastapi.routing import APIRoute
from pydantic import ValidationError

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.table_import import reader
from api.table_import.reader import TableError
from api.uploads import accept, accept_bytes
from api.utils import content_disposition
from apps.orphans import shield

from . import exports, importing, needs, services, signatures
from .access import COLLECT, MANAGE, VIEW, VIEW_IDENTITY, Viewer, current_viewer, need
from .schemas import AssessmentIn, DeviceIn, ResolveMemberIn, RevealIn, RoundIn, RoundUpdate, SyncIn, SyncItem

logger = logging.getLogger(__name__)
# Failures that may pass by themselves: the phone keeps the item and tries again later.
_PASSING = (OperationalError, InterfaceError, IntegrityError)


def _code_of(errors) -> str | None:
    for err in errors:
        message = str(err.get("msg", ""))
        if "error.assessments." in message:
            return "error.assessments." + message.split("error.assessments.", 1)[1].split(":", 1)[0]
    return None


class _CodedValidation(APIRoute):
    """A body our validators refused answers its error code (`{"detail": "error.assessments.…"}`), like every
    other refusal, instead of pydantic's list."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def coded(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                code = _code_of(exc.errors())
                if code is None:
                    raise
                raise HTTPException(status_code=422, detail=code) from exc

        return coded


router = APIRouter(
    prefix="/charities/{charity_id}",
    tags=["assessments"],
    route_class=_CodedValidation,
)

READS = Depends(require_permission(VIEW, COLLECT, MANAGE))
WRITES = Depends(require_permission(COLLECT, MANAGE))
MANAGES = Depends(require_permission(MANAGE))
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


async def _run(fn, *args, **kwargs):
    try:
        return await sync_to_async(fn)(*args, **kwargs)
    except TableError as problem:
        raise HTTPException(status_code=problem.status, detail=problem.code) from problem


# ── rounds ──


@router.get("/assessment-rounds", dependencies=[READS])
async def list_rounds(charity=Depends(get_charity_from_path)):
    return await _run(services.list_rounds_sync, charity)


@router.post("/assessment-rounds", status_code=201, dependencies=[MANAGES])
async def create_round(data: RoundIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _run(services.create_round_sync, charity, user, data.model_dump())


@router.get("/assessment-rounds/{round_id}", dependencies=[READS])
async def get_round(round_id: UUID, charity=Depends(get_charity_from_path)):
    return await _run(services.get_round_sync, charity, round_id)


@router.patch("/assessment-rounds/{round_id}", dependencies=[MANAGES])
async def update_round(round_id: UUID, data: RoundUpdate, charity=Depends(get_charity_from_path)):
    return await _run(services.update_round_sync, charity, round_id, data.model_dump(exclude_unset=True))


@router.delete("/assessment-rounds/{round_id}", status_code=204, dependencies=[MANAGES])
async def delete_round(round_id: UUID, charity=Depends(get_charity_from_path)):
    await _run(services.delete_round_sync, charity, round_id)


# ── the phone ──


@router.get("/assessments/device", dependencies=[READS])
async def assessment_device(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """Whether the person marked their device as shared. The phone queue stores nothing on a shared device; asked here
    too, so the answer does not depend on the surveys module being on."""
    from api.surveys.collect import shared_device

    return {"device": {"shared": await _run(shared_device, user, charity)}}


@router.put("/assessments/device", dependencies=[READS])
async def set_assessment_device(data: DeviceIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """The same mark as the surveys' one; it changes nobody else's setting."""
    from api.surveys.collect import set_shared_device_sync

    return {"device": await _run(set_shared_device_sync, user, charity, data.shared)}


# ── needs map ──


@router.get("/assessments/needs", dependencies=[READS])
async def needs_summary(round_id: UUID | None = None, charity=Depends(get_charity_from_path)):
    await _own_round(charity, round_id)
    return await _run(needs.summary_sync, charity, round_id)


async def _own_round(charity, round_id) -> None:
    """A round named in a query must be this organization's (404 otherwise, never an empty answer)."""
    if round_id is not None:
        await _run(services.round_or_404, charity, round_id)


def _filter_key(key: str) -> str:
    if key not in needs.FILTER_KEYS:
        raise HTTPException(status_code=404, detail="error.assessments.unknown_filter")
    return key


@router.get("/assessments/needs/{filter_key}", dependencies=[READS])
async def needs_list(
    filter_key: str,
    round_id: UUID | None = None,
    region: str | None = Query(None, max_length=120),
    community: str | None = Query(None, max_length=100),
    charity=Depends(get_charity_from_path),
    viewer: Viewer = Depends(current_viewer),
):
    await _own_round(charity, round_id)
    return await _run(needs.list_sync, charity, viewer, _filter_key(filter_key), round_id, region, community)


# ── export ──


def _list_filters(
    round_id: UUID | None = None,
    household_id: UUID | None = None,
    latest_only: bool = True,
    q: str | None = Query(None, max_length=100),
    region: str | None = Query(None, max_length=120),
    community: str | None = Query(None, max_length=100),
    source: str | None = Query(None, max_length=10),
    intervention: str | None = Query(None, max_length=40),
    consent_missing: bool = False,
    needs_review: bool = False,
    protection_concern: bool = False,
    page: int = Query(1, ge=1, le=10_000),
) -> dict:
    return {
        "round_id": round_id, "household_id": household_id, "latest_only": latest_only, "q": q, "region": region,
        "community": community, "source": source, "intervention": intervention, "consent_missing": consent_missing,
        "needs_review": needs_review, "protection_concern": protection_concern, "page": page,
    }  # fmt: skip


def _export_sync(charity, viewer: Viewer, filters: dict, fmt: str, include_sensitive: bool, reason: str):
    rows = services.filtered_rows(charity, viewer, filters)
    if include_sensitive:
        prefetch_related_objects(rows, "members")
    return exports.export_sync(
        charity, viewer, rows, fmt, include_sensitive, reason,
        protection_filtered=services.protection_filtered(viewer, filters),
    )  # fmt: skip


@router.get("/assessments/export", dependencies=[MANAGES])
async def export_assessments(
    format: str = Query("xlsx", pattern="^(csv|xlsx)$"),
    include_sensitive: bool = False,
    reason: str = Query("", max_length=500),
    filters: dict = Depends(_list_filters),
    charity=Depends(get_charity_from_path),
    viewer: Viewer = Depends(current_viewer),
):
    if include_sensitive:
        need(viewer.export_sensitive and viewer.sensitive)
    # A list by the protection flag says of every row that a concern was seen: a reason, like sensitive columns.
    if (include_sensitive or services.protection_filtered(viewer, filters)) and len(reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="error.assessments.reason_required")
    content, media_type, extension = await _run(
        _export_sync, charity, viewer, filters, format, include_sensitive, reason
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": content_disposition(f"household-assessments.{extension}")},
    )


# ── import ──


def _json_form(raw: str | None, code: str):
    if raw in (None, ""):
        return None
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=code) from exc


@router.get("/assessments/import/template.xlsx", dependencies=[MANAGES])
async def import_template():
    return Response(
        content=await sync_to_async(importing.template_bytes)(),
        media_type=XLSX,
        headers={"Content-Disposition": content_disposition("household-assessment-import-template.xlsx")},
    )


@router.post("/assessments/import/preview", dependencies=[MANAGES])
async def import_preview(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    round_id: UUID | None = Form(None),
    charity=Depends(get_charity_from_path),
    viewer: Viewer = Depends(current_viewer),
):
    content = (await accept(file, reader.UPLOAD_POLICY))["content"]
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    return await _run(importing.preview_sync, charity, viewer, content, file.filename or "", chosen, round_id)


@router.post("/assessments/import/commit", dependencies=[MANAGES])
async def import_commit(
    file: UploadFile = File(...),
    round_id: UUID | None = Form(None),
    mapping: str | None = Form(None),
    dry_run: bool = Form(True),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    viewer: Viewer = Depends(current_viewer),
):
    content = (await accept(file, reader.UPLOAD_POLICY))["content"]
    if round_id is None:
        raise HTTPException(status_code=400, detail="error.assessments.round_required")
    chosen = _json_form(mapping, "error.import.mapping_mismatch")
    return await _run(
        importing.commit_sync, charity, user, viewer, content, file.filename or "", chosen, round_id, dry_run
    )


@router.get("/assessments/imports", dependencies=[MANAGES])
async def list_imports(charity=Depends(get_charity_from_path)):
    return await _run(importing.list_imports_sync, charity)


@router.post("/assessments/imports/{import_id}/rollback", dependencies=[MANAGES])
async def rollback_import(import_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _run(importing.rollback_sync, charity, user, import_id)


# ── phone sync ──


async def _signature(charity, raw: str | None) -> dict | None:
    data = signatures.decode(raw)
    if data is None:
        return None
    return await accept_bytes(data, "signature.png", signatures.POLICY)


def _item_code(exc: ValidationError) -> str:
    return _code_of(exc.errors()) or "error.assessments.invalid"


def _answer(item: SyncItem, status: str, **extra) -> dict:
    return {"client_uuid": str(item.client_uuid), "status": status, **extra}


async def _save_item(charity, user, viewer: Viewer, item: SyncItem) -> dict:
    existing = await sync_to_async(services.existing_by_client_uuid)(charity, item.client_uuid)
    if existing is not None:
        return _answer(item, "duplicate", id=str(existing.id), code=existing.code)
    services.check_may_version(viewer, item.based_on_id)
    signature = await _signature(charity, item.consent_signature_data)
    data = item.model_dump(exclude={"client_uuid", "submitted_at", "consent_signature_data"}, exclude_unset=True)
    data["round_id"], data["members"] = item.round_id, [m.model_dump() for m in item.members]
    if item.household is not None:
        data["household"] = item.household.model_dump()
    try:
        saved = await sync_to_async(services.save_assessment_sync)(
            charity, user, data, source="field", client_uuid=item.client_uuid, signature=signature, check_stale=False
        )
    except IntegrityError:
        # The same submission arrived twice at once: the first one won.
        existing = await sync_to_async(services.existing_by_client_uuid)(charity, item.client_uuid)
        if existing is None:
            raise
        return _answer(item, "duplicate", id=str(existing.id), code=existing.code)
    warning = {"warning": "possible_duplicate_household"} if saved.possible_duplicate_ids else {}
    return _answer(item, "created", id=str(saved.id), code=saved.code, **warning)


def _log_failure(charity, item: SyncItem, exc: Exception) -> None:
    """Ids, the exception's type and where it was raised: never the message or values (they may hold content)."""
    frame = traceback.extract_tb(exc.__traceback__)[-1] if exc.__traceback__ else None
    logger.error(
        "assessment sync item failed: charity=%s client_uuid=%s error=%s at=%s:%s",
        charity.id,
        item.client_uuid,
        type(exc).__name__,
        frame.filename.rsplit("/", 1)[-1] if frame else "",
        frame.lineno if frame else "",
    )


async def _sync_item(charity, user, viewer: Viewer, raw: dict) -> dict:
    client_uuid = raw.get("client_uuid") if isinstance(raw, dict) else None
    try:
        item = SyncItem.model_validate(raw)
    except ValidationError as exc:
        return {"client_uuid": client_uuid, "status": "rejected", "error": _item_code(exc)}
    try:
        return await _save_item(charity, user, viewer, item)
    except HTTPException as exc:
        # A 5xx (the virus scan away: 503 scan_unavailable) is no verdict on the item: it is sent again later.
        return _answer(item, "retry" if exc.status_code >= 500 else "rejected", error=str(exc.detail))
    except Exception as exc:  # noqa: BLE001 — one item's failure never fails the batch
        _log_failure(charity, item, exc)
        if isinstance(exc, _PASSING):
            return _answer(item, "retry", error="error.assessments.sync_retry")
        return _answer(item, "rejected", error="error.assessments.sync_failed")


@router.post("/assessments/sync", dependencies=[WRITES])
async def sync_assessments(
    data: SyncIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    viewer: Viewer = Depends(current_viewer),
):
    """Each item stands on its own: created / duplicate (the same `client_uuid` arrived before) / rejected / retry
    (the server could not take it now; the phone keeps it and sends it again later). Never a 500 for the batch."""
    return {"results": [await _sync_item(charity, user, viewer, raw) for raw in data.items]}


# ── assessments ──


@router.get("/assessments", dependencies=[READS])
async def list_assessments(
    filters: dict = Depends(_list_filters),
    charity=Depends(get_charity_from_path),
    viewer: Viewer = Depends(current_viewer),
):
    return await _run(services.list_assessments_sync, charity, viewer, filters)


@router.post("/assessments", status_code=201, dependencies=[WRITES])
async def create_assessment(
    data: AssessmentIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    viewer: Viewer = Depends(current_viewer),
):
    services.check_may_version(viewer, data.based_on_id)
    signature = await _signature(charity, data.consent_signature_data)
    payload = data.model_dump(exclude={"consent_signature_data"}, exclude_unset=True)
    payload["round_id"], payload["members"] = data.round_id, [m.model_dump() for m in data.members]
    if data.household is not None:
        payload["household"] = data.household.model_dump()
    saved = await _run(services.save_assessment_sync, charity, user, payload, source="office", signature=signature)
    # The saver's own answer, not an opening of the record: no access-log row (the detail's GET writes one).
    return await _run(services.get_assessment_sync, charity, viewer, saved.id, log=False)


@router.get("/assessments/households/{household_id}", dependencies=[READS])
async def household_assessments(
    household_id: UUID, charity=Depends(get_charity_from_path), viewer: Viewer = Depends(current_viewer)
):
    return await _run(services.household_summary_sync, charity, viewer, household_id)


@router.get("/assessments/{assessment_id}", dependencies=[READS])
async def get_assessment(
    assessment_id: UUID, charity=Depends(get_charity_from_path), viewer: Viewer = Depends(current_viewer)
):
    return await _run(services.get_assessment_sync, charity, viewer, assessment_id)


@router.delete("/assessments/{assessment_id}", status_code=204, dependencies=[MANAGES])
async def delete_assessment(
    assessment_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    sees_children = await sync_to_async(shield.sees_orphan_children)(user, charity)
    await _run(services.delete_assessment_sync, charity, assessment_id, sees_children=sees_children)


@router.post("/assessments/{assessment_id}/members/{member_id}/resolve", dependencies=[WRITES])
async def resolve_member(
    assessment_id: UUID,
    member_id: UUID,
    data: ResolveMemberIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    return await _run(
        services.resolve_member_sync, charity, user, assessment_id, member_id, data.action, data.beneficiary_id
    )


@router.post("/assessments/{assessment_id}/reveal-document", dependencies=[Depends(require_permission(VIEW_IDENTITY))])
async def reveal_document(
    assessment_id: UUID,
    data: RevealIn = Body(...),
    charity=Depends(get_charity_from_path),
    viewer: Viewer = Depends(current_viewer),
):
    return await _run(services.reveal_document_sync, charity, viewer, assessment_id, data.reason)
