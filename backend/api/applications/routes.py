"""Staff API: application forms (builder) and the applications inbox.

Every route needs `volunteers.view` or `beneficiaries.view` to get in; the kind of the
form/application then decides the exact permission (`*.view`, `*.edit`, `*.delete`,
`*.view_sensitive`) and the module (see `access.py`).
"""

from datetime import date
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from api.dependencies import get_charity_from_path, get_current_user, require_permission

from . import filters as inbox_filters
from . import forms, inbox, review
from .access import access_for
from .schemas import (
    CatalogOut,
    CountsOut,
    DocumentsIn,
    FormCreate,
    FormOut,
    FormTemplateOut,
    FormUpdate,
    Kind,
    Language,
    ReviewIn,
    SubmissionDetail,
    SubmissionPage,
    SubmissionStatus,
)

router = APIRouter(
    prefix="/charities/{charity_id}",
    tags=["applications"],
    dependencies=[Depends(require_permission("volunteers.view", "beneficiaries.view"))],
)


# ── Forms ──


@router.get("/application-forms/catalog", response_model=CatalogOut)
async def form_catalog(kind: Kind, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    access.require(kind, "view")
    return forms.catalog_out(charity, kind)


@router.get("/application-forms/templates", response_model=list[FormTemplateOut])
async def form_templates(kind: Kind, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """Ready-made forms of a kind; `POST /application-forms` with `template` makes one."""
    access = await access_for(user, charity)
    access.require(kind, "view")
    return forms.templates_out(kind)


@router.get("/application-forms", response_model=list[FormOut])
async def list_forms(
    kind: Kind | None = Query(None), charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    if kind:
        access.require(kind, "view")
    return await sync_to_async(forms.list_forms_sync)(charity, [kind] if kind else access.kinds("view"))


@router.post("/application-forms", response_model=FormOut, status_code=status.HTTP_201_CREATED)
async def create_form(payload: FormCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    return await sync_to_async(forms.create_form_sync)(charity, user, access, payload.model_dump())


@router.get("/application-forms/{form_id}", response_model=FormOut)
async def get_form(form_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    return await sync_to_async(forms.form_detail_sync)(charity, access, form_id)


@router.patch("/application-forms/{form_id}", response_model=FormOut)
async def update_form(
    form_id: UUID, payload: FormUpdate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    data = payload.model_dump(exclude_unset=True)
    if data.get("fields") is not None:
        data["fields"] = [f.model_dump() for f in payload.fields]
    return await sync_to_async(forms.update_form_sync)(charity, access, form_id, data)


@router.post("/application-forms/{form_id}/regenerate-token", response_model=FormOut)
async def regenerate_token(form_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    return await sync_to_async(forms.regenerate_token_sync)(charity, access, form_id)


@router.delete("/application-forms/{form_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_form(form_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    await sync_to_async(forms.delete_form_sync)(charity, access, form_id)


# ── Applications ──


def _filters(
    kind: Kind | None = Query(None),
    status_filter: SubmissionStatus | None = Query(None, alias="status"),
    form_id: UUID | None = Query(None),
    volunteer_id: UUID | None = Query(None),
    beneficiary_id: UUID | None = Query(None),
    q: str = Query("", max_length=100),
    submitted_from: date | None = Query(None),
    submitted_to: date | None = Query(None),
    language: Language | None = Query(None),
    documents_requested: bool | None = Query(None),
    gender: str | None = Query(None, max_length=40),
    interest: str | None = Query(None, max_length=120),
    ngo_experience: bool | None = Query(None),
    age_min: int | None = Query(None, ge=0, le=120),
    age_max: int | None = Query(None, ge=0, le=120),
) -> dict:
    """The inbox's filters. Answer filters (gender, interest, ngo_experience, age_*) need `kind=volunteer`; the age
    filter also the right to see birth dates (`volunteers.view_sensitive` or `volunteers.verify_dob`)."""
    return {
        "kind": kind,
        "status": status_filter,
        "form_id": form_id,
        "volunteer_id": volunteer_id,
        "beneficiary_id": beneficiary_id,
        "q": q,
        "submitted_from": submitted_from,
        "submitted_to": submitted_to,
        "language": language,
        "missing_documents": documents_requested,
        "gender": gender,
        "interest": interest,
        "ngo_experience": ngo_experience,
        "age_min": age_min,
        "age_max": age_max,
    }


@router.get("/applications", response_model=SubmissionPage)
async def list_applications(
    filters: dict = Depends(_filters),
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    access = await access_for(user, charity)
    return await sync_to_async(inbox.list_sync)(charity, access, {**filters, "offset": offset, "limit": limit})


@router.get("/applications/export.csv")
async def export_applications(
    filters: dict = Depends(_filters),
    lang: Language = Query("en"),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    """The filtered volunteer applications as CSV (`kind=volunteer`, `volunteers.export`)."""
    access = await access_for(user, charity)
    if filters.get("kind") != "volunteer":
        raise HTTPException(status_code=400, detail="error.applications.export_volunteer_only")
    access.require("volunteer", "export")
    text = await sync_to_async(inbox_filters.csv_text)(charity, access, inbox_filters.Filters(**filters), lang)
    return Response(
        content="\ufeff" + text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="applications.csv"'},
    )


@router.get("/applications/counts", response_model=CountsOut)
async def application_counts(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    return await sync_to_async(inbox.counts_sync)(charity, access)


@router.get("/applications/{submission_id}", response_model=SubmissionDetail)
async def get_application(submission_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    access = await access_for(user, charity)
    return await sync_to_async(inbox.detail_sync)(charity, access, submission_id)


@router.post("/applications/{submission_id}/accept", response_model=SubmissionDetail)
async def accept_application(
    submission_id: UUID, payload: ReviewIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    return await sync_to_async(review.accept_sync)(charity, user, access, submission_id, payload.note)


@router.put("/applications/{submission_id}/missing-documents", response_model=SubmissionDetail)
async def request_documents(
    submission_id: UUID, payload: DocumentsIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    """Ask the applicant of an open volunteer application for documents (e-mailed at once; the optional reminder
    follows), or clear the request with an empty text."""
    access = await access_for(user, charity)
    return await sync_to_async(review.request_documents_sync)(charity, user, access, submission_id, payload.text)


@router.post("/applications/{submission_id}/merge", response_model=SubmissionDetail)
async def merge_application(
    submission_id: UUID, payload: ReviewIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    return await sync_to_async(review.merge_sync)(charity, user, access, submission_id, payload.note)


@router.post("/applications/{submission_id}/reject", response_model=SubmissionDetail)
async def reject_application(
    submission_id: UUID, payload: ReviewIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    return await sync_to_async(review.reject_sync)(charity, user, access, submission_id, payload.note)


@router.delete("/applications/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    submission_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    await sync_to_async(inbox.delete_sync)(charity, access, submission_id)
