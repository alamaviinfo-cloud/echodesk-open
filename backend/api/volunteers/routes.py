"""FastAPI routes for the volunteer registry."""

import csv
import io
from uuid import UUID

from asgiref.sync import sync_to_async
from django.core.files.base import ContentFile
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from api.concurrency import ensure_unchanged, if_match_header
from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.uploads import accept, pipeline
from api.utils import build_media_url
from apps.common.spreadsheet import safe_row
from apps.files.stored_files import delete_later
from apps.teams.models import VolunteerTeamMembership
from apps.volunteers.models import (
    Volunteer,
    VolunteerAvailabilitySlot,
    VolunteerCertification,
    VolunteerDocument,
    VolunteerLanguage,
    VolunteerReference,
    VolunteerSkill,
)
from apps.volunteers.sensitive import VOLUNTEER_SENSITIVE_FIELDS, SensitiveView, sensitive_view_sync, shown_status
from apps.volunteers.services import is_automatic

from . import files, services
from .schemas import (
    AvailabilitySlotCreate,
    AvailabilitySlotOut,
    AvailabilitySlotUpdate,
    CertificationCreate,
    CertificationOut,
    CertificationUpdate,
    DocumentOut,
    LanguageCreate,
    LanguageOut,
    LanguageUpdate,
    PossibleRoleRef,
    ReferenceCreate,
    ReferenceOut,
    ReferenceUpdate,
    SkillCreate,
    SkillOut,
    SkillUpdate,
    StatusLogEntry,
    StatusTransitionRequest,
    VolunteerCreate,
    VolunteerListItem,
    VolunteerListOut,
    VolunteerOut,
    VolunteerRoleCreate,
    VolunteerRoleOut,
    VolunteerRoleUpdate,
    VolunteerTeamAdd,
    VolunteerTeamMembershipOut,
    VolunteerTeamUpdate,
    VolunteerUpdate,
)

router = APIRouter(
    prefix="/charities/{charity_id}/volunteers",
    tags=["volunteers"],
)


# ── Serializers ──


def _skill_out(s: VolunteerSkill) -> SkillOut:
    return SkillOut(
        id=s.id,
        name=s.name,
        proficiency=s.proficiency,
        years_experience=s.years_experience,
        sort_order=s.sort_order,
    )


def _language_out(lang: VolunteerLanguage) -> LanguageOut:
    return LanguageOut(
        id=lang.id,
        language=lang.language,
        proficiency=lang.proficiency,
        can_read=lang.can_read,
        can_write=lang.can_write,
        can_speak=lang.can_speak,
        sort_order=lang.sort_order,
    )


def _certification_out(c: VolunteerCertification) -> CertificationOut:
    return CertificationOut(
        id=c.id,
        name=c.name,
        issuing_organization=c.issuing_organization,
        issue_date=c.issue_date,
        expiry_date=c.expiry_date,
        document_url=files.certification_url(c),
        sort_order=c.sort_order,
    )


def _slot_out(slot: VolunteerAvailabilitySlot) -> AvailabilitySlotOut:
    return AvailabilitySlotOut(
        id=slot.id,
        day_of_week=slot.day_of_week,
        start_time=slot.start_time,
        end_time=slot.end_time,
        sort_order=slot.sort_order,
    )


def _reference_out(r: VolunteerReference) -> ReferenceOut:
    return ReferenceOut(
        id=r.id,
        name=r.name,
        relation=r.relation,
        phone=r.phone,
        email=r.email,
        years_known=r.years_known,
        notes=r.notes,
        sort_order=r.sort_order,
    )


def _document_out(d: VolunteerDocument, *, may_open: bool) -> DocumentOut:
    return DocumentOut(
        id=d.id,
        category=d.category,
        description=d.description,
        file_url=files.document_url(d, may_open=may_open),
        uploaded_at=d.uploaded_at,
        sort_order=d.sort_order,
    )


def _redacted(value: object, can_see_sensitive: bool) -> str:
    return value if can_see_sensitive else ""


def _role_out(r) -> VolunteerRoleOut:
    return VolunteerRoleOut(
        id=r.id,
        charity_id=r.charity_id,
        slug=r.slug,
        name=r.name,
        description=r.description,
        icon=r.icon,
        color=r.color,
        is_system=r.is_system,
        sort_order=r.sort_order,
    )


def _vt_membership_out(tm: VolunteerTeamMembership) -> VolunteerTeamMembershipOut:
    return VolunteerTeamMembershipOut(
        id=tm.id,
        team_id=tm.team_id,
        team_slug=tm.team.slug,
        team_name=tm.team.name,
        icon=tm.team.icon,
        color=tm.team.color,
        role=tm.role,
        is_lead=tm.is_lead,
        joined_at=tm.joined_at,
    )


def _volunteer_out(
    volunteer: Volunteer,
    skills,
    languages,
    certifications,
    availability_slots,
    references,
    documents,
    possible_roles=None,
    teams=None,
    *,
    can_see_risk: bool = False,
    can_see_sensitive: bool = False,
    can_see_dob: bool = False,
    can_open_documents: bool = False,
) -> VolunteerOut:
    possible_roles = possible_roles or []
    teams = teams or []
    return VolunteerOut(
        id=volunteer.id,
        charity_id=volunteer.charity_id,
        code=volunteer.code,
        first_name=volunteer.first_name,
        last_name=volunteer.last_name,
        full_name=volunteer.full_name,
        email=volunteer.email,
        phone=volunteer.phone,
        photo_url=build_media_url(volunteer.photo.url) if volunteer.photo else "",
        date_of_birth=volunteer.date_of_birth if can_see_dob else None,
        gender=volunteer.gender,
        nationality=volunteer.nationality,
        national_id_number=_redacted(volunteer.national_id_number, can_see_sensitive),
        address_line1=volunteer.address_line1,
        address_line2=volunteer.address_line2,
        city=volunteer.city,
        state=volunteer.state,
        postcode=volunteer.postcode,
        country=volunteer.country,
        emergency_contact_name=volunteer.emergency_contact_name,
        emergency_contact_relation=volunteer.emergency_contact_relation,
        emergency_contact_phone=volunteer.emergency_contact_phone,
        emergency_contact_email=volunteer.emergency_contact_email,
        availability_frequency=volunteer.availability_frequency,
        hours_per_week_min=volunteer.hours_per_week_min,
        hours_per_week_max=volunteer.hours_per_week_max,
        willing_to_travel=volunteer.willing_to_travel,
        travel_radius_km=volunteer.travel_radius_km,
        earliest_start_date=volunteer.earliest_start_date,
        commitment_months=volunteer.commitment_months,
        allergies=_redacted(volunteer.allergies, can_see_sensitive),
        medical_conditions=_redacted(volunteer.medical_conditions, can_see_sensitive),
        accessibility_needs=_redacted(volunteer.accessibility_needs, can_see_sensitive),
        dietary_restrictions=_redacted(volunteer.dietary_restrictions, can_see_sensitive),
        background_check_status=volunteer.background_check_status,
        background_check_consent_at=volunteer.background_check_consent_at,
        motivation=volunteer.motivation,
        previous_experience=volunteer.previous_experience,
        interests=volunteer.interests or [],
        notes_internal=_redacted(volunteer.notes_internal, can_see_sensitive),
        agreed_code_of_conduct_at=volunteer.agreed_code_of_conduct_at,
        agreed_data_privacy_at=volunteer.agreed_data_privacy_at,
        agreed_photo_release_at=volunteer.agreed_photo_release_at,
        agreed_terms_at=volunteer.agreed_terms_at,
        consent_channel=volunteer.consent_channel,
        volunteer_type=volunteer.volunteer_type,
        status=shown_status(volunteer.status, can_see_risk),
        applied_at=volunteer.applied_at,
        reviewed_at=volunteer.reviewed_at,
        interviewed_at=volunteer.interviewed_at,
        approved_at=volunteer.approved_at,
        activated_at=volunteer.activated_at,
        deactivated_at=volunteer.deactivated_at,
        rejected_at=volunteer.rejected_at,
        rejection_reason=volunteer.rejection_reason,
        last_activity_at=volunteer.last_activity_at,
        leaved_at=volunteer.leaved_at,
        leaved_reason=volunteer.leaved_reason if can_see_risk else "",  # the note of the last step, see below
        skills=[_skill_out(s) for s in skills],
        languages=[_language_out(la) for la in languages],
        certifications=[_certification_out(c) for c in certifications],
        availability_slots=[_slot_out(slot) for slot in availability_slots],
        references=[_reference_out(r) for r in references],
        documents=[_document_out(d, may_open=can_open_documents) for d in documents],
        possible_roles=[_role_out(r) for r in possible_roles],
        teams=[_vt_membership_out(tm) for tm in teams],
        created_by_id=volunteer.created_by_id,
        created_at=volunteer.created_at,
        updated_at=volunteer.updated_at,
    )


async def _sensitive_view(user, charity) -> SensitiveView:
    """Owners + volunteers.view_sensitive see ID/health/internal-notes fields; the date of birth also with
    volunteers.verify_dob; the real risk status with volunteers.view_risk."""
    return await sync_to_async(sensitive_view_sync)(user, charity)


async def _build_volunteer_response(
    volunteer_id: UUID,
    *,
    view: SensitiveView,  # required: every response must decide, or edits would leak health/ID data, DOB or risk
) -> VolunteerOut:
    loaded = await services.load_full_volunteer(volunteer_id)
    if not loaded:
        raise HTTPException(status_code=404, detail="error.volunteer.not_found")
    return _volunteer_out(
        *loaded,
        can_see_risk=view.risk,
        can_see_sensitive=view.fields,
        can_see_dob=view.date_of_birth,
        can_open_documents=view.documents,
    )


# ── List ──


@router.get(
    "",
    response_model=VolunteerListOut,
    dependencies=[Depends(require_permission("volunteers.view"))],
)
async def list_volunteers(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    status_filter: str | None = Query(None, alias="status"),
    availability: str | None = None,
    search: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    sees_risk = (await _sensitive_view(user, charity)).risk
    count, rows = await services.list_volunteers(
        charity.id,
        sees_risk=sees_risk,
        status=status_filter,
        availability_frequency=availability,
        search=search,
        offset=offset,
        limit=limit,
    )
    results = []
    for v in rows:
        possible_slugs = [r.slug for r in v.possible_roles.all()]
        team_slugs = [tm.team.slug for tm in v.team_memberships.all()]
        results.append(
            VolunteerListItem(
                id=v.id,
                code=v.code,
                full_name=v.full_name,
                email=v.email,
                phone=v.phone,
                status=shown_status(v.status, sees_risk),
                volunteer_type=v.volunteer_type,
                availability_frequency=v.availability_frequency,
                photo_url=build_media_url(v.photo.url) if v.photo else "",
                applied_at=v.applied_at,
                last_activity_at=v.last_activity_at,
                created_at=v.created_at,
                possible_role_slugs=possible_slugs,
                team_slugs=team_slugs,
            )
        )
    return VolunteerListOut(count=count, results=results)


# ── Create / Get / Update / Delete ──


@router.post(
    "",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.create"))],
)
async def create_volunteer(
    data: VolunteerCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.create_volunteer(charity, data.model_dump(), user)
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.get(
    "/export.csv",
    dependencies=[Depends(require_permission("volunteers.export"))],
)
async def export_csv(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    sees_risk = (await _sensitive_view(user, charity)).risk
    count, rows = await services.list_volunteers(charity.id, sees_risk=sees_risk, offset=0, limit=10_000)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        safe_row(
            [
                "code",
                "first_name",
                "last_name",
                "email",
                "phone",
                "status",
                "availability_frequency",
                "hours_per_week_min",
                "hours_per_week_max",
                "city",
                "country",
                "applied_at",
                "approved_at",
                "activated_at",
            ]
        )
    )
    for v in rows:
        writer.writerow(
            safe_row(
                [
                    v.code,
                    v.first_name,
                    v.last_name,
                    v.email,
                    v.phone,
                    shown_status(v.status, sees_risk),
                    v.availability_frequency,
                    v.hours_per_week_min or "",
                    v.hours_per_week_max or "",
                    v.city,
                    v.country,
                    v.applied_at.isoformat(),
                    v.approved_at.isoformat() if v.approved_at else "",
                    v.activated_at.isoformat() if v.activated_at else "",
                ]
            )
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{charity.slug}-volunteers.csv"',
        },
    )


@router.get(
    "/{volunteer_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.view"))],
)
async def get_volunteer(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    await services.get_volunteer(charity, volunteer_id)
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer_id, view=view)


@router.patch(
    "/{volunteer_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_volunteer(
    volunteer_id: UUID,
    data: VolunteerUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    if_match: str | None = Depends(if_match_header),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await ensure_unchanged(Volunteer, volunteer_id, charity.id, if_match)
    view = await _sensitive_view(user, charity)
    payload = data.model_dump(exclude_unset=True)
    if not view.date_of_birth:
        payload.pop("date_of_birth", None)
    if not view.fields:
        for field in VOLUNTEER_SENSITIVE_FIELDS:
            payload.pop(field, None)
    await services.update_volunteer(volunteer, payload)
    return await _build_volunteer_response(volunteer.id, view=view)


@router.delete(
    "/{volunteer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("volunteers.delete"))],
)
async def delete_volunteer(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.soft_delete_volunteer(volunteer)


# ── Photo ──


@router.post(
    "/{volunteer_id}/photo",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def upload_photo(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    file: UploadFile = File(...),
):
    upload = await accept(file, PHOTO_POLICY)
    volunteer = await services.get_volunteer(charity, volunteer_id)
    replaced = volunteer.photo.name
    volunteer.photo.save(upload["filename"], ContentFile(upload["content"]), save=False)
    await volunteer.asave()
    await sync_to_async(delete_later)(volunteer.photo.storage, replaced)  # a replaced photo leaves the storage
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


# ── Status transition + audit log ──


@router.post(
    "/{volunteer_id}/transition",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.change_status", "volunteers.edit"))],
)
async def transition_volunteer_status(
    volunteer_id: UUID,
    payload: StatusTransitionRequest,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    view = await _sensitive_view(user, charity)
    await services.transition_status(volunteer, payload.to_status, user, payload.note, sees_risk=view.risk)
    return await _build_volunteer_response(volunteer.id, view=view)


@router.post(
    "/{volunteer_id}/refresh-status",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.change_status", "volunteers.edit", "volunteers.view"))],
)
async def refresh_volunteer_status_endpoint(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    """Recompute Active/Inactive/Risk for this volunteer based on activity + type threshold."""
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.refresh_volunteer_status(volunteer)
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


def _status_log_out(log, sees_risk: bool) -> StatusLogEntry | None:
    """One row as this reader sees it. A move between "inactive" and "risk" is "inactive → inactive" without the
    right to see the risk, which would give it away: that row is left out."""
    from_status, to_status = shown_status(log.from_status, sees_risk), shown_status(log.to_status, sees_risk)
    if from_status == to_status:
        return None
    automatic = is_automatic(log)
    return StatusLogEntry(
        id=log.id,
        from_status=from_status,
        to_status=to_status,
        changed_by_id=log.changed_by_id,
        changed_by_name=log.changed_by.full_name if log.changed_by else "",
        changed_at=log.changed_at,
        # Free text about a step may name the risk. A note missing only there would tell which steps it is about.
        note=log.note if sees_risk and not automatic else "",
        automatic=automatic,
    )


@router.get(
    "/{volunteer_id}/status-log",
    response_model=list[StatusLogEntry],
    dependencies=[Depends(require_permission("volunteers.view"))],
)
async def status_log(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    log_entries = await services.get_status_log(volunteer)
    sees_risk = (await _sensitive_view(user, charity)).risk
    return [entry for entry in (_status_log_out(e, sees_risk) for e in log_entries) if entry is not None]


# ── Sub-resource CRUD ──


@router.post(
    "/{volunteer_id}/skills",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def create_skill(
    volunteer_id: UUID,
    data: SkillCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.create_skill(volunteer, data.model_dump())
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.patch(
    "/{volunteer_id}/skills/{skill_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_skill(
    volunteer_id: UUID,
    skill_id: UUID,
    data: SkillUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerSkill, volunteer, skill_id, error_code="error.volunteer.skill_not_found"
    )
    await services.update_skill(obj, data.model_dump(exclude_unset=True))
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/skills/{skill_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def delete_skill(
    volunteer_id: UUID,
    skill_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerSkill, volunteer, skill_id, error_code="error.volunteer.skill_not_found"
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.post(
    "/{volunteer_id}/languages",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def create_language(
    volunteer_id: UUID,
    data: LanguageCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.create_language(volunteer, data.model_dump())
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.patch(
    "/{volunteer_id}/languages/{language_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_language(
    volunteer_id: UUID,
    language_id: UUID,
    data: LanguageUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerLanguage, volunteer, language_id, error_code="error.volunteer.language_not_found"
    )
    await services.update_language(obj, data.model_dump(exclude_unset=True))
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/languages/{language_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def delete_language(
    volunteer_id: UUID,
    language_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerLanguage, volunteer, language_id, error_code="error.volunteer.language_not_found"
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.post(
    "/{volunteer_id}/certifications",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def create_certification(
    volunteer_id: UUID,
    data: CertificationCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.create_certification(volunteer, data.model_dump())
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.patch(
    "/{volunteer_id}/certifications/{cert_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def update_certification(
    volunteer_id: UUID,
    cert_id: UUID,
    data: CertificationUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerCertification,
        volunteer,
        cert_id,
        error_code="error.volunteer.certification_not_found",
    )
    await services.update_certification(obj, data.model_dump(exclude_unset=True))
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/certifications/{cert_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def delete_certification(
    volunteer_id: UUID,
    cert_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerCertification,
        volunteer,
        cert_id,
        error_code="error.volunteer.certification_not_found",
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.post(
    "/{volunteer_id}/availability",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def create_availability(
    volunteer_id: UUID,
    data: AvailabilitySlotCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.create_availability_slot(volunteer, data.model_dump())
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.patch(
    "/{volunteer_id}/availability/{slot_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_availability(
    volunteer_id: UUID,
    slot_id: UUID,
    data: AvailabilitySlotUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerAvailabilitySlot,
        volunteer,
        slot_id,
        error_code="error.volunteer.availability_not_found",
    )
    await services.update_availability_slot(obj, data.model_dump(exclude_unset=True))
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/availability/{slot_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def delete_availability(
    volunteer_id: UUID,
    slot_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerAvailabilitySlot,
        volunteer,
        slot_id,
        error_code="error.volunteer.availability_not_found",
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.post(
    "/{volunteer_id}/references",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def create_reference(
    volunteer_id: UUID,
    data: ReferenceCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.create_reference(volunteer, data.model_dump())
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.patch(
    "/{volunteer_id}/references/{ref_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_reference(
    volunteer_id: UUID,
    ref_id: UUID,
    data: ReferenceUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerReference,
        volunteer,
        ref_id,
        error_code="error.volunteer.reference_not_found",
    )
    await services.update_reference(obj, data.model_dump(exclude_unset=True))
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/references/{ref_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def delete_reference(
    volunteer_id: UUID,
    ref_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerReference,
        volunteer,
        ref_id,
        error_code="error.volunteer.reference_not_found",
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


# ── Documents (multipart) ──


MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_DOCUMENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
DOCUMENT_POLICY = pipeline.Policy(
    frozenset(ALLOWED_DOCUMENT_TYPES) | pipeline.IMAGES,
    MAX_DOCUMENT_BYTES,
    too_large=("error.volunteer.file_too_large", 400),
    not_allowed=("error.volunteer.invalid_file_type", 400),
)
PHOTO_POLICY = pipeline.Policy(
    pipeline.IMAGES, MAX_DOCUMENT_BYTES, not_allowed=("error.volunteer.invalid_image_type", 400)
)


@router.post(
    "/{volunteer_id}/documents",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def upload_document(
    volunteer_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    category: str = Form("other"),
    description: str = Form(""),
    file: UploadFile = File(...),
):
    upload = await accept(file, DOCUMENT_POLICY)
    volunteer = await services.get_volunteer(charity, volunteer_id)
    django_file = ContentFile(upload["content"], name=upload["filename"])
    await services.create_document(
        volunteer,
        category=category,
        description=description,
        uploaded_by=user,
        file_obj=django_file,
        file_name=upload["filename"],
    )
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


@router.delete(
    "/{volunteer_id}/documents/{document_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.manage_documents", "volunteers.edit"))],
)
async def delete_document(
    volunteer_id: UUID,
    document_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    obj = await services.get_sub_or_404(
        VolunteerDocument,
        volunteer,
        document_id,
        error_code="error.volunteer.document_not_found",
    )
    await obj.adelete()
    return await _build_volunteer_response(volunteer.id, view=await _sensitive_view(user, charity))


# ── Volunteer-role catalog (charity-level) ──

roles_router = APIRouter(prefix="/charities/{charity_id}/volunteer-roles", tags=["volunteers"])


@roles_router.get(
    "",
    response_model=list[VolunteerRoleOut],
    dependencies=[Depends(require_permission("volunteers.view"))],
)
async def list_roles(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    roles = await services.list_volunteer_roles(charity.id)
    return [_role_out(r) for r in roles]


@roles_router.post(
    "",
    response_model=VolunteerRoleOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def create_role(
    data: VolunteerRoleCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    role = await services.create_volunteer_role(charity, data.model_dump())
    return _role_out(role)


@roles_router.patch(
    "/{role_id}",
    response_model=VolunteerRoleOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_role(
    role_id: UUID,
    data: VolunteerRoleUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    role = await services.get_volunteer_role(charity, role_id)
    role = await services.update_volunteer_role(role, data.model_dump(exclude_unset=True))
    return _role_out(role)


@roles_router.delete(
    "/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def delete_role(
    role_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    role = await services.get_volunteer_role(charity, role_id)
    await services.delete_volunteer_role(role)


# ── Per-volunteer role assignment ──


@router.post(
    "/{volunteer_id}/possible-roles",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def add_possible_role(
    volunteer_id: UUID,
    data: PossibleRoleRef,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.add_possible_role(volunteer, data.role_id)
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer.id, view=view)


@router.delete(
    "/{volunteer_id}/possible-roles/{role_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def remove_possible_role(
    volunteer_id: UUID,
    role_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.remove_possible_role(volunteer, role_id)
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer.id, view=view)


# ── Per-volunteer team assignment ──


@router.post(
    "/{volunteer_id}/teams",
    response_model=VolunteerOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def add_team_to_volunteer(
    volunteer_id: UUID,
    data: VolunteerTeamAdd,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    await services.add_volunteer_to_team(volunteer, data.model_dump())
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer.id, view=view)


@router.patch(
    "/{volunteer_id}/teams/{tm_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def update_volunteer_team(
    volunteer_id: UUID,
    tm_id: UUID,
    data: VolunteerTeamUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    tm = await VolunteerTeamMembership.objects.filter(id=tm_id, volunteer=volunteer).afirst()
    if not tm:
        raise HTTPException(status_code=404, detail="error.team.member_not_found")
    await services.update_volunteer_team(tm, data.model_dump(exclude_unset=True))
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer.id, view=view)


@router.delete(
    "/{volunteer_id}/teams/{tm_id}",
    response_model=VolunteerOut,
    dependencies=[Depends(require_permission("volunteers.edit"))],
)
async def remove_team_from_volunteer(
    volunteer_id: UUID,
    tm_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    volunteer = await services.get_volunteer(charity, volunteer_id)
    tm = await VolunteerTeamMembership.objects.filter(id=tm_id, volunteer=volunteer).afirst()
    if not tm:
        raise HTTPException(status_code=404, detail="error.team.member_not_found")
    await tm.adelete()
    view = await _sensitive_view(user, charity)
    return await _build_volunteer_response(volunteer.id, view=view)
