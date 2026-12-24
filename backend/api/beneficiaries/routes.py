"""FastAPI routes for the beneficiary module."""

from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response, StreamingResponse

from api.beneficiaries.privacy import (
    beneficiary_page,
    feedback_access,
    feedback_page,
    household_page,
    redact_beneficiary,
    redact_feedback,
    redact_household,
    refuse_hidden_writes,
    sensitive_access,
)
from api.concurrency import ensure_unchanged, if_match_header
from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.table_import import reader
from api.uploads import accept, pipeline
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.beneficiaries.sensitive import BENEFICIARY_FIELDS, HOUSEHOLD_FIELDS

from . import services, signed_lists
from .schemas import (
    BeneficiaryCounts,
    BeneficiaryCreate,
    BeneficiaryListOut,
    BeneficiaryLookupOut,
    BeneficiaryOut,
    BeneficiaryUpdate,
    DistributionCreate,
    DistributionListOut,
    DistributionOut,
    DistributionUpdate,
    FeedbackCounts,
    FeedbackCreate,
    FeedbackListOut,
    FeedbackOut,
    FeedbackUpdate,
    HouseholdCreate,
    HouseholdDetailOut,
    HouseholdListOut,
    HouseholdOut,
    HouseholdUpdate,
    ImportCommitIn,
    ImportCommitOut,
    ImportPreviewOut,
    NoteCreate,
    NoteOut,
    PublicFeedbackFormOut,
    PublicFeedbackIn,
    ReachReport,
    SignedListOut,
    StatusLogEntry,
    StatusTransitionRequest,
)


async def orphan_children_shield(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> None:
    """Children with an orphan file stay out of this module unless the person holds `orphans.program`
    (apps/orphans/shield.py)."""
    from apps.orphans import shield

    # Set here, in the request's own context, so the services' threads (sync_to_async copies it) read it.
    shield.set_visible(await sync_to_async(shield.sees_orphan_children)(user, charity))


router = APIRouter(
    prefix="/charities/{charity_id}",
    tags=["beneficiaries"],
    dependencies=[Depends(orphan_children_shield)],
)
public_router = APIRouter(prefix="/public", tags=["beneficiaries-public"])


@public_router.get("/charities/{charity_id}/feedback-form", response_model=PublicFeedbackFormOut)
async def public_feedback_form(charity_id: UUID):
    form = await services.public_feedback_form(charity_id)
    if not form:
        raise HTTPException(status_code=404, detail="error.charity.not_found")
    return form


@public_router.post("/beneficiary-feedback", status_code=status.HTTP_201_CREATED)
async def public_submit_feedback(data: PublicFeedbackIn):
    ok = await services.public_create_feedback(data.model_dump())
    if not ok:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return {"ok": True}


# ── Counts ──


@router.get(
    "/beneficiary-counts",
    response_model=BeneficiaryCounts,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def beneficiary_counts(charity=Depends(get_charity_from_path)):
    return await services.counts(charity.id)


@router.get(
    "/beneficiary-reach-report",
    response_model=ReachReport,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def beneficiary_reach_report(charity=Depends(get_charity_from_path)):
    return await services.reach_report(charity.id)


# ── Import / export (declared before /{id} routes) ──


IMPORT_POLICY = reader.UPLOAD_POLICY.but(empty=("error.beneficiaries.empty_file", 400))
SIGNATURE_POLICY = pipeline.Policy(pipeline.IMAGES, 2 * 1024 * 1024)


@router.post(
    "/beneficiaries/import/preview",
    response_model=ImportPreviewOut,
    dependencies=[Depends(require_permission("beneficiaries.import", "beneficiaries.create"))],
)
async def import_preview(file: UploadFile = File(...), charity=Depends(get_charity_from_path)):
    upload = await accept(file, IMPORT_POLICY)
    rows, detected = services.parse_import_file(upload["content"], upload["filename"])
    if not rows:
        raise HTTPException(status_code=400, detail="error.beneficiaries.empty_file")
    preview = await services.validate_rows(charity.id, rows)
    preview["columns_detected"] = detected
    return preview


@router.post(
    "/beneficiaries/import/commit",
    response_model=ImportCommitOut,
    dependencies=[Depends(require_permission("beneficiaries.import", "beneficiaries.create"))],
)
async def import_commit(data: ImportCommitIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    # The rows come from the client: re-check every one instead of trusting the preview.
    checked = await services.validate_rows(charity.id, [r.model_dump() for r in data.rows])
    valid_rows = [row["data"] for row in checked["rows"] if row["valid"]]
    return await services.commit_import(charity, user, valid_rows)


@router.get(
    "/beneficiaries/export.csv",
    dependencies=[Depends(require_permission("beneficiaries.export"))],
)
async def export_csv(charity=Depends(get_charity_from_path), sees_sensitive: bool = Depends(sensitive_access)):
    text = await services.export_csv(charity.id, sees_sensitive)
    return StreamingResponse(
        iter([text]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=beneficiaries.csv"},
    )


@router.get(
    "/beneficiaries/export.xlsx",
    dependencies=[Depends(require_permission("beneficiaries.export"))],
)
async def export_xlsx(charity=Depends(get_charity_from_path), sees_sensitive: bool = Depends(sensitive_access)):
    content = await services.export_xlsx(charity.id, sees_sensitive)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=beneficiaries.xlsx"},
    )


# ── Individuals ──


@router.get(
    "/beneficiaries",
    response_model=BeneficiaryListOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def list_beneficiaries(
    household_id: UUID | None = Query(None),
    community: str | None = Query(None),
    vulnerability: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    archived: bool | None = Query(None, description="true=only archived, false=exclude archived, omit=all"),
    possible_duplicates: bool = Query(False, description="Only people who share an ID number with another person"),
    q: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    # Filtering on a hidden value would reveal it: the vulnerability and duplicate filters and phone/ID search need
    # view_sensitive.
    page = await services.list_beneficiaries(
        charity.id,
        {
            "household_id": household_id,
            "community": community,
            "vulnerability": vulnerability if sees_sensitive else None,
            "possible_duplicates": possible_duplicates and sees_sensitive,
            "status": status_filter,
            "archived": archived,
            "q": q,
            "sensitive_search": sees_sensitive,
            "offset": offset,
            "limit": limit,
        },
    )
    return beneficiary_page(page, sees_sensitive)


@router.get(
    "/beneficiaries/lookup",
    response_model=BeneficiaryLookupOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def lookup_beneficiaries(
    q: str = Query("", max_length=100),
    limit: int = Query(10, ge=1, le=30),
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    """Field search (quick distribution): name / code / household code, plus phone and ID
    number for people who may see them. Without `q` it lists the newest registrations."""
    page = await services.lookup_beneficiaries(charity.id, q.strip(), sees_sensitive, limit)
    if not sees_sensitive:
        page["results"] = [{**row, "phone": "", "sensitive_hidden": True} for row in page["results"]]
    return page


@router.post(
    "/beneficiaries",
    response_model=BeneficiaryOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.create"))],
)
async def create_beneficiary(
    data: BeneficiaryCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    return await services.create_beneficiary(charity, user, data.model_dump(exclude_unset=True))


@router.get(
    "/beneficiaries/{beneficiary_id}/notes",
    response_model=list[NoteOut],
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def list_beneficiary_notes(
    beneficiary_id: UUID,
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    # The case log holds the most sensitive details of a person's situation.
    if not sees_sensitive:
        raise HTTPException(status_code=403, detail="error.beneficiaries.sensitive_forbidden")
    result = await services.list_notes(charity, beneficiary_id)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result


@router.post(
    "/beneficiaries/{beneficiary_id}/notes",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.edit", "beneficiaries.create"))],
)
async def create_beneficiary_note(
    beneficiary_id: UUID,
    data: NoteCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    return await services.create_note(charity, user, beneficiary_id, data.model_dump())


@router.delete(
    "/beneficiaries/{beneficiary_id}/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("beneficiaries.edit", "beneficiaries.create"))],
)
async def delete_beneficiary_note(
    beneficiary_id: UUID,
    note_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    if not await services.delete_note(charity, user, beneficiary_id, note_id):
        raise HTTPException(status_code=404, detail="error.beneficiaries.note_not_found")


@router.get(
    "/beneficiaries/{beneficiary_id}",
    response_model=BeneficiaryOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def get_beneficiary(
    beneficiary_id: UUID,
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    result = await services.get_beneficiary_serialized(charity, beneficiary_id)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result if sees_sensitive else redact_beneficiary(result)


@router.patch(
    "/beneficiaries/{beneficiary_id}",
    response_model=BeneficiaryOut,
    dependencies=[Depends(require_permission("beneficiaries.edit"))],
)
async def update_beneficiary(
    beneficiary_id: UUID,
    data: BeneficiaryUpdate,
    charity=Depends(get_charity_from_path),
    if_match: str | None = Depends(if_match_header),
    sees_sensitive: bool = Depends(sensitive_access),
    user=Depends(get_current_user),
):
    changes = data.model_dump(exclude_unset=True)
    refuse_hidden_writes(changes, BENEFICIARY_FIELDS, sees_sensitive)
    if if_match:
        # The child shield first: a hidden child answers 404, never "someone changed it".
        await services.get_beneficiary_or_404(charity, beneficiary_id)
        await ensure_unchanged(Beneficiary, beneficiary_id, charity.id, if_match)
    result = await services.update_beneficiary(charity, beneficiary_id, changes, user)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    # An editor without view_sensitive gets the record back as the read shows it: an in-place save puts this
    # answer on screen.
    return result if sees_sensitive else redact_beneficiary(result)


@router.delete(
    "/beneficiaries/{beneficiary_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("beneficiaries.delete"))],
)
async def delete_beneficiary(beneficiary_id: UUID, charity=Depends(get_charity_from_path)):
    if not await services.delete_beneficiary(charity, beneficiary_id):
        # Nothing deleted: a missing record, or a child the shield hides (the screen must not say "deleted").
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")


@router.post(
    "/beneficiaries/{beneficiary_id}/transition",
    response_model=BeneficiaryOut,
    dependencies=[Depends(require_permission("beneficiaries.change_status", "beneficiaries.edit"))],
)
async def transition_beneficiary_status(
    beneficiary_id: UUID,
    payload: StatusTransitionRequest,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    sees_sensitive: bool = Depends(sensitive_access),
):
    result = await services.transition_status(charity, beneficiary_id, payload.to_status, user, payload.note)
    return result if sees_sensitive else redact_beneficiary(result)


@router.get(
    "/beneficiaries/{beneficiary_id}/status-log",
    response_model=list[StatusLogEntry],
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def beneficiary_status_log(
    beneficiary_id: UUID,
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    beneficiary = await services.get_beneficiary_or_404(charity, beneficiary_id)
    entries = await services.get_status_log(beneficiary)
    return [
        StatusLogEntry(
            id=e.id,
            from_status=e.from_status,
            to_status=e.to_status,
            changed_by_id=e.changed_by_id,
            changed_by_name=e.changed_by.full_name if e.changed_by else "",
            changed_at=e.changed_at,
            note=e.note if sees_sensitive else "",  # free text, as the notes on the person are
        )
        for e in entries
    ]


# ── Households ──


@router.get(
    "/households",
    response_model=HouseholdListOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def list_households(
    community: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    q: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    page = await services.list_households(
        charity.id,
        {
            "community": community,
            "status": status_filter,
            "q": q,
            "sensitive_search": sees_sensitive,
            "offset": offset,
            "limit": limit,
        },
    )
    return household_page(page, sees_sensitive)


@router.post(
    "/households",
    response_model=HouseholdDetailOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.create"))],
)
async def create_household(
    data: HouseholdCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    return await services.create_household(charity, user, data.model_dump(exclude_unset=True))


@router.get(
    "/households/{household_id}",
    response_model=HouseholdDetailOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def get_household(
    household_id: UUID,
    charity=Depends(get_charity_from_path),
    sees_sensitive: bool = Depends(sensitive_access),
):
    result = await services.get_household_detail(charity, household_id)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result if sees_sensitive else redact_household(result)


@router.patch(
    "/households/{household_id}",
    response_model=HouseholdOut,
    dependencies=[Depends(require_permission("beneficiaries.edit"))],
)
async def update_household(
    household_id: UUID,
    data: HouseholdUpdate,
    charity=Depends(get_charity_from_path),
    if_match: str | None = Depends(if_match_header),
    sees_sensitive: bool = Depends(sensitive_access),
):
    changes = data.model_dump(exclude_unset=True)
    refuse_hidden_writes(changes, HOUSEHOLD_FIELDS, sees_sensitive)
    if if_match:
        # The household page saves one field with the version it shows.
        await ensure_unchanged(BeneficiaryHousehold, household_id, charity.id, if_match)
    result = await services.update_household(charity, household_id, changes)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result if sees_sensitive else redact_household(result)


@router.delete(
    "/households/{household_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("beneficiaries.delete"))],
)
async def delete_household(household_id: UUID, charity=Depends(get_charity_from_path)):
    await services.delete_household(charity, household_id)


# ── Distributions (aid records + signature) ──


@router.get(
    "/distributions",
    response_model=DistributionListOut,
    dependencies=[Depends(require_permission("beneficiaries.view"))],
)
async def list_distributions(
    beneficiary_id: UUID | None = Query(None),
    household_id: UUID | None = Query(None),
    aid_type: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=300),
    charity=Depends(get_charity_from_path),
):
    page = await services.list_distributions(
        charity.id,
        {
            "beneficiary_id": beneficiary_id,
            "household_id": household_id,
            "aid_type": aid_type,
            "status": status_filter,
            "offset": offset,
            "limit": limit,
        },
    )
    return page


@router.post(
    "/distributions",
    response_model=DistributionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.distribute", "beneficiaries.edit"))],
)
async def create_distribution(
    data: DistributionCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    return await services.create_distribution(charity, user, data.model_dump(exclude_unset=True))


@router.patch(
    "/distributions/{dist_id}",
    response_model=DistributionOut,
    dependencies=[Depends(require_permission("beneficiaries.distribute", "beneficiaries.edit"))],
)
async def update_distribution(dist_id: UUID, data: DistributionUpdate, charity=Depends(get_charity_from_path)):
    result = await services.update_distribution(charity, dist_id, data.model_dump(exclude_unset=True))
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result


@router.post(
    "/distributions/{dist_id}/signature",
    response_model=DistributionOut,
    dependencies=[Depends(require_permission("beneficiaries.distribute", "beneficiaries.edit"))],
)
async def set_signature(dist_id: UUID, file: UploadFile = File(...), charity=Depends(get_charity_from_path)):
    upload = await accept(file, SIGNATURE_POLICY, fallback_name="signature.png")
    result = await services.set_signature(charity, dist_id, upload["filename"], upload["content"])
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result


@router.post(
    "/distributions/{dist_id}/signed-list",
    response_model=SignedListOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.distribute", "beneficiaries.edit"))],
)
async def attach_signed_list(
    dist_id: UUID, file: UploadFile = File(...), charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    upload = await accept(file, signed_lists.POLICY)
    return await sync_to_async(signed_lists.attach_sync)(charity, user, dist_id, upload)


@router.delete(
    "/distributions/{dist_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("beneficiaries.delete"))],
)
async def delete_distribution(dist_id: UUID, charity=Depends(get_charity_from_path)):
    await services.delete_distribution(charity, dist_id)


# ── Feedback / CFM ──


@router.get(
    "/feedback-counts",
    response_model=FeedbackCounts,
    dependencies=[Depends(require_permission("beneficiaries.feedback", "beneficiaries.view"))],
)
async def feedback_counts(charity=Depends(get_charity_from_path)):
    return await services.feedback_counts(charity.id)


@router.get(
    "/feedback",
    response_model=FeedbackListOut,
    dependencies=[Depends(require_permission("beneficiaries.feedback", "beneficiaries.view"))],
)
async def list_feedback(
    type_filter: str | None = Query(None, alias="type"),
    status_filter: str | None = Query(None, alias="status"),
    beneficiary_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=300),
    charity=Depends(get_charity_from_path),
    handles_feedback: bool = Depends(feedback_access),
):
    page = await services.list_feedback(
        charity.id,
        {
            "type": type_filter,
            "status": status_filter,
            "beneficiary_id": beneficiary_id,
            "offset": offset,
            "limit": limit,
        },
        handles_feedback,
    )
    return feedback_page(page, handles_feedback)


@router.post(
    "/feedback",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("beneficiaries.feedback", "beneficiaries.create"))],
)
async def create_feedback(data: FeedbackCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await services.create_feedback(charity, user, data.model_dump(exclude_unset=True))


@router.patch(
    "/feedback/{fb_id}",
    response_model=FeedbackOut,
    dependencies=[Depends(require_permission("beneficiaries.feedback", "beneficiaries.edit"))],
)
async def update_feedback(
    fb_id: UUID,
    data: FeedbackUpdate,
    charity=Depends(get_charity_from_path),
    handles_feedback: bool = Depends(feedback_access),
):
    result = await services.update_feedback(charity, fb_id, data.model_dump(exclude_unset=True), handles_feedback)
    if result is None:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return result if handles_feedback else redact_feedback(result)


@router.delete(
    "/feedback/{fb_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("beneficiaries.feedback", "beneficiaries.delete"))],
)
async def delete_feedback(
    fb_id: UUID, charity=Depends(get_charity_from_path), handles_feedback: bool = Depends(feedback_access)
):
    await services.delete_feedback(charity, fb_id, handles_feedback)
