"""Business logic for volunteer endpoints."""

from datetime import datetime, timezone
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Q
from django.utils.text import slugify
from fastapi import HTTPException

from apps.teams.models import Team, VolunteerTeamMembership
from apps.volunteers import minors
from apps.volunteers import services as activity_services
from apps.volunteers.models import (
    Volunteer,
    VolunteerAvailabilitySlot,
    VolunteerCertification,
    VolunteerDocument,
    VolunteerLanguage,
    VolunteerReference,
    VolunteerRole,
    VolunteerSkill,
    VolunteerStatusLog,
)

# Allowed status transitions. Source-of-truth for the workflow.
# Adds Risk and Leaved on top of the legacy pipeline so previously-set states
# stay valid while the new auto-computed ones become reachable.
TRANSITION_GRAPH: dict[str, set[str]] = {
    Volunteer.Status.APPLIED: {
        Volunteer.Status.UNDER_REVIEW,
        Volunteer.Status.REJECTED,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.UNDER_REVIEW: {
        Volunteer.Status.APPROVED,
        Volunteer.Status.ACTIVE,
        Volunteer.Status.INACTIVE,
        Volunteer.Status.REJECTED,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.APPROVED: {
        Volunteer.Status.ACTIVE,
        Volunteer.Status.INACTIVE,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.ACTIVE: {
        Volunteer.Status.INACTIVE,
        Volunteer.Status.RISK,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.INACTIVE: {
        Volunteer.Status.ACTIVE,
        Volunteer.Status.RISK,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.RISK: {
        Volunteer.Status.ACTIVE,
        Volunteer.Status.INACTIVE,
        Volunteer.Status.LEAVED,
    },
    Volunteer.Status.REJECTED: set(),
    Volunteer.Status.LEAVED: {
        Volunteer.Status.ACTIVE,
        Volunteer.Status.INACTIVE,
    },
}

STATUS_TIMESTAMP_FIELD = {
    Volunteer.Status.UNDER_REVIEW: "reviewed_at",
    Volunteer.Status.APPROVED: "approved_at",
    Volunteer.Status.ACTIVE: "activated_at",
    Volunteer.Status.INACTIVE: "deactivated_at",
    # The same as for "inactive", which is what most people read: a missing date would tell the two apart.
    Volunteer.Status.RISK: "deactivated_at",
    Volunteer.Status.REJECTED: "rejected_at",
    Volunteer.Status.LEAVED: "leaved_at",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── Volunteer CRUD ──


def _resolve_unique_code_sync(charity_id: UUID) -> str:
    year = _now().year
    prefix = f"V-{year}-"
    count = Volunteer.objects.filter(charity_id=charity_id, code__startswith=prefix).count()
    seq = count + 1
    code = f"{prefix}{seq:04d}"
    # Guard against rare race: bump until unique
    while Volunteer.objects.filter(charity_id=charity_id, code=code).exists():
        seq += 1
        code = f"{prefix}{seq:04d}"
    return code


def _stamp_agreements(volunteer: Volunteer, data: dict, *, on_create: bool):
    """Convert boolean agreement flags into timestamp fields."""
    now = _now()
    mapping = {
        "agreed_code_of_conduct": "agreed_code_of_conduct_at",
        "agreed_data_privacy": "agreed_data_privacy_at",
        "agreed_photo_release": "agreed_photo_release_at",
        "agreed_terms": "agreed_terms_at",
    }
    for flag_field, ts_field in mapping.items():
        if flag_field in data:
            agreed = data.pop(flag_field)
            if agreed:
                # Stamp only if not yet stamped (preserve original consent date)
                if not getattr(volunteer, ts_field):
                    setattr(volunteer, ts_field, now)
            else:
                # Explicit revocation
                if not on_create:
                    setattr(volunteer, ts_field, None)

    if "background_check_consent" in data:
        consented = data.pop("background_check_consent")
        if consented and not volunteer.background_check_consent_at:
            volunteer.background_check_consent_at = now
        elif not consented and not on_create:
            volunteer.background_check_consent_at = None


def refuse_under_minimum_age(birth) -> None:
    """No volunteers under 18, whichever door the record comes through."""
    try:
        minors.refuse_under_minimum_age(birth)
    except minors.MinorsError as error:
        raise HTTPException(status_code=error.status_code, detail=error.code) from None


def create_volunteer_sync(charity, data: dict, user) -> Volunteer:
    """Sync core of `create_volunteer`, for callers that create inside their own transaction
    (public application forms)."""
    refuse_under_minimum_age(data.get("date_of_birth"))
    # A deleted record keeps its address (one record per address in the database; the import brings it back).
    if Volunteer.objects.filter(charity=charity, email=data["email"]).exists():
        raise HTTPException(status_code=400, detail="error.volunteer.email_exists")

    code = _resolve_unique_code_sync(charity.id)
    volunteer = Volunteer(charity=charity, code=code, created_by=user)
    _stamp_agreements(volunteer, data, on_create=True)
    for field, value in data.items():
        setattr(volunteer, field, value)
    volunteer.save()
    return volunteer


async def create_volunteer(charity, data: dict, user) -> Volunteer:
    return await sync_to_async(create_volunteer_sync)(charity, data, user)


def update_volunteer_sync(volunteer: Volunteer, data: dict) -> Volunteer:
    """Sync core of `update_volunteer`; writes every sent key (`None` clears nullable fields)."""
    if data.get("date_of_birth") is not None and data["date_of_birth"] != volunteer.date_of_birth:
        refuse_under_minimum_age(data["date_of_birth"])
    if "email" in data and data["email"] is not None and data["email"] != volunteer.email:
        clash = (
            Volunteer.objects.filter(charity_id=volunteer.charity_id, email=data["email"])
            .exclude(id=volunteer.id)
            .exists()
        )
        if clash:
            raise HTTPException(status_code=400, detail="error.volunteer.email_exists")

    _stamp_agreements(volunteer, data, on_create=False)
    for field, value in data.items():
        setattr(volunteer, field, value)
    volunteer.save()
    return volunteer


async def update_volunteer(volunteer: Volunteer, data: dict) -> Volunteer:
    return await sync_to_async(update_volunteer_sync)(volunteer, data)


async def soft_delete_volunteer(volunteer: Volunteer):
    volunteer.is_deleted = True
    await volunteer.asave()


# ── Listing ──


def _status_q(status: str, sees_risk: bool) -> Q:
    """The status filter as the viewer reads the statuses: without `volunteers.view_risk`, risk is "inactive"."""
    if sees_risk or status not in (Volunteer.Status.RISK, Volunteer.Status.INACTIVE):
        return Q(status=status)
    if status == Volunteer.Status.RISK:
        return Q(pk__in=[])
    return Q(status__in=[Volunteer.Status.INACTIVE, Volunteer.Status.RISK])


def _list_volunteers_sync(
    charity_id: UUID,
    *,
    sees_risk: bool,
    status: str | None,
    availability_frequency: str | None,
    search: str | None,
    offset: int,
    limit: int,
):
    qs = Volunteer.objects.filter(charity_id=charity_id, is_deleted=False).prefetch_related(
        "possible_roles",
        "team_memberships__team",
    )
    if status:
        qs = qs.filter(_status_q(status, sees_risk))
    if availability_frequency:
        qs = qs.filter(availability_frequency=availability_frequency)
    if search:
        qs = qs.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(code__icontains=search)
        )
    count = qs.count()
    rows = list(qs[offset : offset + limit])
    return count, rows


async def list_volunteers(
    charity_id: UUID,
    *,
    sees_risk: bool,
    status: str | None = None,
    availability_frequency: str | None = None,
    search: str | None = None,
    offset: int = 0,
    limit: int = 20,
):
    return await sync_to_async(_list_volunteers_sync)(
        charity_id,
        sees_risk=sees_risk,
        status=status,
        availability_frequency=availability_frequency,
        search=search,
        offset=offset,
        limit=limit,
    )


def _load_full_volunteer_sync(volunteer_id: UUID) -> tuple:
    volunteer = (
        Volunteer.objects.select_related("charity", "created_by").filter(id=volunteer_id, is_deleted=False).first()
    )
    if not volunteer:
        return None
    skills = list(volunteer.skills.all())
    languages = list(volunteer.languages.all())
    certifications = list(volunteer.certifications.all())
    availability_slots = list(volunteer.availability_slots.all())
    references = list(volunteer.references.all())
    documents = list(volunteer.documents.all())
    possible_roles = list(volunteer.possible_roles.all().order_by("sort_order", "name"))
    teams = list(volunteer.team_memberships.select_related("team").order_by("-is_lead", "joined_at"))
    return (
        volunteer,
        skills,
        languages,
        certifications,
        availability_slots,
        references,
        documents,
        possible_roles,
        teams,
    )


async def load_full_volunteer(volunteer_id: UUID):
    return await sync_to_async(_load_full_volunteer_sync)(volunteer_id)


async def get_volunteer(charity, volunteer_id: UUID) -> Volunteer:
    volunteer = await Volunteer.objects.filter(id=volunteer_id, charity=charity, is_deleted=False).afirst()
    if not volunteer:
        raise HTTPException(status_code=404, detail="error.volunteer.not_found")
    return volunteer


# ── Status transitions ──


def _transition_sync(volunteer_id: UUID, to_status: str, actor_id, note: str, *, sees_risk: bool):
    """`sees_risk`: may the person see the "risk" status? Without it "risk" is "inactive" in every answer, so a move
    to either from either is refused alike."""
    unseen = {Volunteer.Status.INACTIVE, Volunteer.Status.RISK}
    with transaction.atomic():
        volunteer = Volunteer.objects.select_for_update().get(id=volunteer_id)
        from_status = volunteer.status
        refused = not sees_risk and (to_status == Volunteer.Status.RISK or {from_status, to_status} <= unseen)
        if refused or to_status not in TRANSITION_GRAPH.get(from_status, set()):
            raise HTTPException(status_code=400, detail="error.volunteer.invalid_transition")
        if to_status in (Volunteer.Status.APPROVED, Volunteer.Status.ACTIVE):
            # Staff may have verified a date under 18 since the record was made.
            refuse_under_minimum_age(volunteer.date_of_birth)
        if {from_status, to_status} <= unseen:
            # Nothing else may change, `updated_at` included: others see no step at all (`recompute_and_save`).
            volunteer.status = to_status
            volunteer.save(update_fields=["status"])
            _log_step(volunteer, from_status, to_status, actor_id, note)
            return volunteer
        now = _now()
        ts_field = STATUS_TIMESTAMP_FIELD.get(to_status)
        if ts_field:
            setattr(volunteer, ts_field, now)
        if to_status == Volunteer.Status.REJECTED and note:
            volunteer.rejection_reason = note
        if to_status == Volunteer.Status.LEAVED and note:
            volunteer.leaved_reason = note
        # Reactivating from LEAVED — clear the leave timestamp/reason.
        if from_status == Volunteer.Status.LEAVED and to_status in (
            Volunteer.Status.ACTIVE,
            Volunteer.Status.INACTIVE,
        ):
            volunteer.leaved_at = None
            volunteer.leaved_reason = ""
        volunteer.status = to_status
        volunteer.save()

        _log_step(volunteer, from_status, to_status, actor_id, note)
        return volunteer


def _log_step(volunteer: Volunteer, from_status: str, to_status: str, actor_id, note: str) -> None:
    VolunteerStatusLog.objects.create(
        volunteer=volunteer, from_status=from_status, to_status=to_status, changed_by_id=actor_id, note=note
    )


async def transition_status(volunteer: Volunteer, to_status: str, actor, note: str = "", *, sees_risk: bool):
    return await sync_to_async(_transition_sync)(
        volunteer.id, to_status, actor.id if actor else None, note, sees_risk=sees_risk
    )


# ── Auto status recompute ──


def _refresh_status_sync(volunteer_id: UUID) -> Volunteer:
    volunteer = Volunteer.objects.get(id=volunteer_id)
    return activity_services.recompute_and_save(volunteer)


async def refresh_volunteer_status(volunteer: Volunteer) -> Volunteer:
    return await sync_to_async(_refresh_status_sync)(volunteer.id)


async def get_status_log(volunteer: Volunteer):
    return [log async for log in volunteer.status_log.select_related("changed_by").all()]


# ── Sub-resource CRUD (generic helpers) ──


def _sub_owned_by_volunteer(model, volunteer: Volunteer, sub_id: UUID):
    return model.objects.filter(id=sub_id, volunteer=volunteer)


async def get_sub_or_404(model, volunteer: Volunteer, sub_id: UUID, *, error_code: str):
    obj = await _sub_owned_by_volunteer(model, volunteer, sub_id).afirst()
    if not obj:
        raise HTTPException(status_code=404, detail=error_code)
    return obj


# Skills
async def create_skill(volunteer: Volunteer, data: dict) -> VolunteerSkill:
    return await VolunteerSkill.objects.acreate(volunteer=volunteer, **data)


async def update_skill(skill: VolunteerSkill, data: dict) -> VolunteerSkill:
    for field, value in data.items():
        setattr(skill, field, value)
    await skill.asave()
    return skill


# Languages
async def create_language(volunteer: Volunteer, data: dict) -> VolunteerLanguage:
    return await VolunteerLanguage.objects.acreate(volunteer=volunteer, **data)


async def update_language(lang: VolunteerLanguage, data: dict) -> VolunteerLanguage:
    for field, value in data.items():
        setattr(lang, field, value)
    await lang.asave()
    return lang


# Certifications
async def create_certification(volunteer: Volunteer, data: dict) -> VolunteerCertification:
    return await VolunteerCertification.objects.acreate(volunteer=volunteer, **data)


async def update_certification(cert: VolunteerCertification, data: dict) -> VolunteerCertification:
    for field, value in data.items():
        setattr(cert, field, value)
    await cert.asave()
    return cert


# Availability slots
async def create_availability_slot(volunteer: Volunteer, data: dict) -> VolunteerAvailabilitySlot:
    return await VolunteerAvailabilitySlot.objects.acreate(volunteer=volunteer, **data)


async def update_availability_slot(slot: VolunteerAvailabilitySlot, data: dict) -> VolunteerAvailabilitySlot:
    for field, value in data.items():
        setattr(slot, field, value)
    await slot.asave()
    return slot


# References
async def create_reference(volunteer: Volunteer, data: dict) -> VolunteerReference:
    return await VolunteerReference.objects.acreate(volunteer=volunteer, **data)


async def update_reference(ref: VolunteerReference, data: dict) -> VolunteerReference:
    for field, value in data.items():
        setattr(ref, field, value)
    await ref.asave()
    return ref


# ── Documents (multipart) ──


async def create_document(
    volunteer: Volunteer, *, category: str, description: str, uploaded_by, file_obj, file_name
) -> VolunteerDocument:
    doc = VolunteerDocument(
        volunteer=volunteer,
        category=category,
        description=description,
        uploaded_by=uploaded_by,
    )
    doc.file.save(file_name, file_obj, save=False)
    await doc.asave()
    return doc


# ── Volunteer-role catalog ──


def _list_volunteer_roles_sync(charity_id: UUID):
    return list(VolunteerRole.objects.filter(charity_id=charity_id))


async def list_volunteer_roles(charity_id: UUID):
    return await sync_to_async(_list_volunteer_roles_sync)(charity_id)


async def get_volunteer_role(charity, role_id: UUID) -> VolunteerRole:
    role = await VolunteerRole.objects.filter(id=role_id, charity=charity).afirst()
    if not role:
        raise HTTPException(status_code=404, detail="error.volunteer_role.not_found")
    return role


def _unique_role_slug_sync(charity_id: UUID, base: str) -> str:
    slug = slugify(base, allow_unicode=False) or "role"
    candidate = slug
    counter = 2
    while VolunteerRole.objects.filter(charity_id=charity_id, slug=candidate).exists():
        candidate = f"{slug}-{counter}"
        counter += 1
    return candidate


async def create_volunteer_role(charity, data: dict) -> VolunteerRole:
    slug = data.pop("slug", None)
    if slug:
        slug = slugify(slug, allow_unicode=False)
        if await VolunteerRole.objects.filter(charity=charity, slug=slug).aexists():
            raise HTTPException(status_code=400, detail="error.volunteer_role.slug_exists")
    else:
        slug = await sync_to_async(_unique_role_slug_sync)(charity.id, data["name"])
    return await VolunteerRole.objects.acreate(charity=charity, slug=slug, **data)


async def update_volunteer_role(role: VolunteerRole, data: dict) -> VolunteerRole:
    if role.is_system:
        data.pop("slug", None)
    if "slug" in data and data["slug"] is not None:
        new_slug = slugify(data["slug"], allow_unicode=False)
        if new_slug != role.slug:
            if (
                await VolunteerRole.objects.filter(charity_id=role.charity_id, slug=new_slug)
                .exclude(id=role.id)
                .aexists()
            ):
                raise HTTPException(status_code=400, detail="error.volunteer_role.slug_exists")
            data["slug"] = new_slug
    for field, value in data.items():
        setattr(role, field, value)
    await role.asave()
    return role


async def delete_volunteer_role(role: VolunteerRole):
    if role.is_system:
        raise HTTPException(status_code=400, detail="error.volunteer_role.cannot_delete_system")
    await role.adelete()


# ── Per-volunteer role assignment ──


def _add_possible_role_sync(volunteer_id: UUID, role_id: UUID):
    volunteer = Volunteer.objects.get(id=volunteer_id)
    role = VolunteerRole.objects.filter(id=role_id, charity_id=volunteer.charity_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="error.volunteer_role.not_found")
    volunteer.possible_roles.add(role)


async def add_possible_role(volunteer: Volunteer, role_id: UUID):
    await sync_to_async(_add_possible_role_sync)(volunteer.id, role_id)


def _remove_possible_role_sync(volunteer_id: UUID, role_id: UUID):
    volunteer = Volunteer.objects.get(id=volunteer_id)
    volunteer.possible_roles.remove(role_id)


async def remove_possible_role(volunteer: Volunteer, role_id: UUID):
    await sync_to_async(_remove_possible_role_sync)(volunteer.id, role_id)


# ── Per-volunteer team assignment ──


async def add_volunteer_to_team(volunteer: Volunteer, data: dict) -> VolunteerTeamMembership:
    team_id = data.pop("team_id")
    team = await Team.objects.filter(id=team_id, charity_id=volunteer.charity_id).afirst()
    if not team:
        raise HTTPException(status_code=404, detail="error.team.not_found")
    if await VolunteerTeamMembership.objects.filter(team=team, volunteer=volunteer).aexists():
        raise HTTPException(status_code=400, detail="error.team.member_exists")
    return await VolunteerTeamMembership.objects.acreate(team=team, volunteer=volunteer, **data)


async def update_volunteer_team(tm: VolunteerTeamMembership, data: dict) -> VolunteerTeamMembership:
    for field, value in data.items():
        setattr(tm, field, value)
    await tm.asave()
    return tm
