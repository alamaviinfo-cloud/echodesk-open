"""Answering and collecting: staff answering an internal survey, enumerators collecting in the field (online or
from the device's queue), and the shared step that stores a response (also used by the public link).

Responses are append-only and idempotent: the device's `client_uuid` is unique per organization, so a retry,
a replay from another tab or a lost answer never makes a second row (the first row's id comes back).
"""

import contextlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from fastapi import HTTPException

from api.scoping import INVALID_REFERENCE, ensure_rows_sync
from apps.history import context as change_context
from apps.orphans import shield
from apps.surveys.models import (
    DevicePreference,
    Survey,
    SurveyCollector,
    SurveyMedia,
    SurveyResponse,
    SurveyVersion,
)

from . import security
from .access import COLLECT, MANAGE, SurveyAccess, access_sync, staff_membership
from .answers import AnswerError, CleanAnswers, collect
from .definition import MEDIA_TYPES, questions_of
from .errors import SurveyError
from .serialize import current_version

# A field response filled offline before the survey closed still counts when it arrives this late at most.
OFFLINE_GRACE = timedelta(days=30)
# Device clocks run fast: a submitted time this far ahead of ours is taken as "now".
CLOCK_SKEW = timedelta(minutes=5)


def _now() -> datetime:
    return timezone.now()


# ── who may answer / collect ──


@dataclass
class Standing:
    """What one person may do in one organization, read once for a list of surveys."""

    access: SurveyAccess
    is_staff: bool
    role_ids: set = field(default_factory=set)
    team_ids: set = field(default_factory=set)
    collector_survey_ids: set = field(default_factory=set)

    def in_audience(self, survey: Survey) -> bool:
        if not self.is_staff:
            return False
        roles = {str(value) for value in survey.audience_role_ids or []}
        teams = {str(value) for value in survey.audience_team_ids or []}
        if not roles and not teams:
            return True
        return bool(roles & self.role_ids or teams & self.team_ids)

    def may_collect(self, survey: Survey) -> bool:
        if not self.is_staff:
            return False
        if self.access.can(MANAGE):
            return True
        return self.access.can(COLLECT) and str(survey.id) in self.collector_survey_ids

    def modes(self, survey: Survey) -> list[str]:
        modes = []
        if survey.internal_enabled and self.in_audience(survey):
            modes.append("internal")
        if survey.field_enabled and self.may_collect(survey):
            modes.append("field")
        return modes


def standing_sync(user, charity) -> Standing:
    from apps.rbac.models import RoleAssignment
    from apps.teams.models import TeamMembership

    membership = staff_membership(user, charity)
    standing = Standing(access=access_sync(user, charity), is_staff=membership is not None)
    if membership is None:
        return standing
    standing.role_ids = {
        str(v) for v in RoleAssignment.objects.filter(membership=membership).values_list("role_id", flat=True)
    }
    standing.team_ids = {
        str(v) for v in TeamMembership.objects.filter(membership=membership).values_list("team_id", flat=True)
    }
    standing.collector_survey_ids = {
        str(v)
        for v in SurveyCollector.objects.filter(user=user, survey__charity=charity).values_list("survey_id", flat=True)
    }
    return standing


def shared_device(user, charity) -> bool:
    """Whether the person said they collect on a shared device (default: no). The app stores nothing on a shared
    device: offline copies belong only on one's own."""
    return DevicePreference.objects.filter(charity=charity, user=user, shared_device=True).exists()


def set_shared_device_sync(user, charity, shared: bool) -> dict:
    DevicePreference.objects.update_or_create(charity=charity, user=user, defaults={"shared_device": shared})
    return {"shared": shared}


# ── what the person gets ──


def _answered(survey: Survey, user) -> bool:
    if not survey.one_response_per_person:
        return False
    responses = SurveyResponse.objects.filter(survey=survey, channel=SurveyResponse.Channel.INTERNAL)
    if survey.anonymous:
        return responses.filter(respondent_key_hash=security.respondent_hash(survey.id, str(user.id))).exists()
    return responses.filter(respondent=user).exists()


def collect_out(survey: Survey, version: SurveyVersion, modes: list[str], user) -> dict:
    return {
        "id": survey.id,
        "title": survey.title or {},
        "description": survey.description or {},
        "thank_you": survey.thank_you or {},
        "purpose": survey.purpose,
        "status": survey.status,
        "modes": modes,
        "languages": survey.languages,
        "default_language": survey.default_language,
        "version": {"id": version.id, "number": version.number, "definition": version.definition},
        "anonymous": survey.anonymous,
        "one_response_per_person": survey.one_response_per_person,
        "answered": "internal" in modes and _answered(survey, user),
        "link_beneficiary": survey.link_beneficiary,
        "closes_at": survey.closes_at,
    }


def taking_now(survey: Survey, now: datetime) -> bool:
    if survey.status != Survey.Status.OPEN:
        return False
    if survey.opens_at and now < survey.opens_at:
        return False
    return not (survey.closes_at and now > survey.closes_at)


def mine_sync(charity, user) -> dict:
    standing = standing_sync(user, charity)
    now = _now()
    surveys = []
    candidates = (
        Survey.objects.filter(charity=charity, status=Survey.Status.OPEN)
        .filter(Q(internal_enabled=True) | Q(field_enabled=True))
        .order_by("-created_at")
    )
    for survey in candidates:
        modes = standing.modes(survey)
        if modes and taking_now(survey, now):
            surveys.append(collect_out(survey, current_version(survey), modes, user))
    return {"device": {"shared": shared_device(user, charity)}, "surveys": surveys}


def collect_detail_sync(charity, user, survey_id) -> dict:
    survey = Survey.objects.filter(charity=charity, id=survey_id).first()
    if survey is None:
        raise SurveyError("not_found", 404)
    standing = standing_sync(user, charity)
    modes = standing.modes(survey)
    # Managers may open a draft (or a survey without their mode) as a preview; nothing they send is taken.
    if not modes and not (standing.is_staff and standing.access.can(MANAGE)):
        raise SurveyError("not_allowed", 403)
    return collect_out(survey, current_version(survey), modes, user)


# ── storing a response (staff and public) ──


@dataclass
class NewResponse:
    survey: Survey
    version: SurveyVersion
    channel: str
    language: str
    clean: CleanAnswers
    submitted_at: datetime
    uploader_id: object = None
    respondent_id: object = None
    collector_id: object = None
    beneficiary_id: object = None
    household_id: object = None
    location_label: str = ""
    client_uuid: object = None
    started_at: datetime | None = None
    respondent_key_hash: str = ""
    consent_at: datetime | None = None
    consent_text: str = ""
    ip_hash: str = ""
    user_agent: str = ""


def _media_rows(new: NewResponse) -> list[SurveyMedia]:
    """The uploads the photo/signature answers name: this survey's, this question's, by this uploader, unused."""
    if not new.clean.media:
        return []
    rows = {
        str(row.id): row
        for row in SurveyMedia.objects.select_for_update().filter(
            survey=new.survey, id__in=list(new.clean.media.values()), uploaded_by_id=new.uploader_id, response=None
        )
    }
    found = []
    for key, media_id in new.clean.media.items():
        row = rows.get(media_id)
        if row is None or row.question_key != key:
            raise SurveyError("media_missing", 400, key)
        found.append(row)
    return found


def record_sync(new: NewResponse) -> SurveyResponse:
    """Create the response inside the caller's transaction and attach its media."""
    media = _media_rows(new)
    location = new.clean.location
    response = SurveyResponse.objects.create(
        charity_id=new.survey.charity_id,
        survey=new.survey,
        version=new.version,
        channel=new.channel,
        language=new.language,
        answers=new.clean.answers,
        sensitive_answers=new.clean.sensitive,
        respondent_id=new.respondent_id,
        collector_id=new.collector_id,
        beneficiary_id=new.beneficiary_id,
        household_id=new.household_id,
        location_label=(new.location_label or "").strip()[:120],
        latitude=location[0] if location else None,
        longitude=location[1] if location else None,
        client_uuid=new.client_uuid,
        started_at=new.started_at,
        submitted_at=new.submitted_at,
        respondent_key_hash=new.respondent_key_hash,
        consent_at=new.consent_at,
        consent_text=new.consent_text,
        ip_hash=new.ip_hash,
        user_agent=(new.user_agent or "")[:300],
    )
    anonymous = new.channel == SurveyResponse.Channel.INTERNAL and new.survey.anonymous
    for row in media:
        row.response = response
        if anonymous:
            # Who uploaded an anonymous answer's photo is forgotten once it is attached.
            row.uploaded_by = None
        row.save(update_fields=["response", "uploaded_by"])
    return response


def answers_or_error(version: SurveyVersion, raw) -> CleanAnswers:
    try:
        return collect(version.definition, raw)
    except AnswerError as exc:
        raise SurveyError(exc.code, 400, exc.question_key) from None


def language_of(survey: Survey, language: str) -> str:
    return language if language in (survey.languages or []) else survey.default_language


# ── staff submissions ──


def _device_time(value: datetime | None, now: datetime) -> datetime:
    if value is None or value > now + CLOCK_SKEW:
        return now
    return value


def _accepts(survey: Survey, channel: str, submitted_at: datetime, now: datetime) -> bool:
    """Open now, or a field response filled offline before the survey closed (and not older than the grace)."""
    if taking_now(survey, now):
        return True
    if channel != SurveyResponse.Channel.FIELD or survey.status == Survey.Status.DRAFT:
        return False
    if now - submitted_at > OFFLINE_GRACE:
        return False
    if survey.opens_at and submitted_at < survey.opens_at:
        return False
    ends = [moment for moment in (survey.closed_at, survey.closes_at) if moment]
    return bool(ends) and submitted_at <= min(ends)


def _check_links(charity, survey: Survey, data: dict, standing: Standing) -> dict:
    """The records a field response points at: this organization's only; a beneficiary needs the survey's
    switch and the person's right to look people up."""
    from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold

    for model, key in ((Beneficiary, "beneficiary_id"), (BeneficiaryHousehold, "household_id")):
        if data.get(key):
            ensure_rows_sync(model, charity.id, [data[key]])
    refuse_hidden_child(data.get("beneficiary_id"))
    links = {"beneficiary_id": data.get("beneficiary_id"), "household_id": data.get("household_id")}
    if not any(links.values()):
        return links
    if data["channel"] != SurveyResponse.Channel.FIELD or not survey.link_beneficiary:
        raise SurveyError("not_allowed", 403)
    if not (standing.access.can("beneficiaries.view") or standing.access.can(MANAGE)):
        raise SurveyError("not_allowed", 403)
    if links["beneficiary_id"]:
        people = Beneficiary.objects.filter(id=links["beneficiary_id"])
        if not links["household_id"]:
            links["household_id"] = people.values_list("household_id", flat=True).first()
        elif not people.filter(household_id=links["household_id"]).exists():
            raise SurveyError(INVALID_REFERENCE, 400)
    return links


def _one_per_person(survey: Survey, channel: str, user, links: dict) -> str:
    """The keyed hash kept for an anonymous internal answer; raises when this person already answered."""
    if channel == SurveyResponse.Channel.INTERNAL:
        key_hash = security.respondent_hash(survey.id, str(user.id)) if survey.anonymous else ""
        if survey.one_response_per_person and _answered(survey, user):
            raise SurveyError("already_answered", 409)
        return key_hash
    beneficiary_id = links.get("beneficiary_id")
    if survey.one_response_per_person and beneficiary_id:
        if SurveyResponse.objects.filter(survey=survey, beneficiary_id=beneficiary_id).exists():
            raise SurveyError("already_answered", 409)
    return ""


def _existing(charity, client_uuid, survey_id, user=None) -> SurveyResponse | None:
    """The row a device key already made. Only its own sender learns of it (an anonymous answer by its keyed hash)."""
    row = (
        SurveyResponse.objects.filter(charity=charity, client_uuid=client_uuid)
        .only("id", "survey_id", "collector_id", "respondent_id", "respondent_key_hash")
        .first()
    )
    if row is None:
        return None
    mine = (
        user is None
        or user.id in (row.collector_id, row.respondent_id)
        or (row.respondent_key_hash and row.respondent_key_hash == security.respondent_hash(survey_id, str(user.id)))
    )
    if row.survey_id != survey_id or not mine:
        raise SurveyError("duplicate_key", 409)
    return row


def refuse_hidden_child(beneficiary_id) -> None:
    """A child with an orphan file is a missing record here: no response is linked to it (apps/orphans/shield.py)."""
    if beneficiary_id and shield.hidden_child_ids([beneficiary_id]):
        raise HTTPException(status_code=400, detail=INVALID_REFERENCE)


def anonymous_context(survey: Survey, channel: str):
    """An anonymous internal answer is written without its author: the change history must not name who answered."""
    if channel == SurveyResponse.Channel.INTERNAL and survey.anonymous:
        return change_context.nested(source=change_context.Source.SYSTEM, actor_id=None, label="survey_anonymous")
    return contextlib.nullcontext()


def submit_sync(charity, user, survey_id, data: dict, standing: Standing | None = None) -> dict:
    survey = Survey.objects.filter(charity=charity, id=survey_id).first()
    if survey is None:
        raise SurveyError("not_found", 404)
    existing = _existing(charity, data["client_uuid"], survey.id, user)
    if existing is not None:
        return {"id": existing.id, "client_uuid": data["client_uuid"], "duplicate": True}
    standing = standing or standing_sync(user, charity)
    links = _check_links(charity, survey, data, standing)
    if data["channel"] not in standing.modes(survey):
        raise SurveyError("not_allowed", 403)
    version = SurveyVersion.objects.filter(survey=survey, id=data["version_id"]).first()
    if version is None:
        raise SurveyError("version_mismatch", 400)
    now = _now()
    submitted_at = _device_time(data.get("submitted_at"), now)
    if not _accepts(survey, data["channel"], submitted_at, now):
        raise SurveyError("closed", 409)
    clean = answers_or_error(version, data.get("answers"))
    internal = data["channel"] == SurveyResponse.Channel.INTERNAL
    try:
        with transaction.atomic(), anonymous_context(survey, data["channel"]):
            Survey.objects.select_for_update().filter(id=survey.id).first()
            key_hash = _one_per_person(survey, data["channel"], user, links)
            response = record_sync(
                NewResponse(
                    survey=survey,
                    version=version,
                    channel=data["channel"],
                    language=language_of(survey, data.get("language") or ""),
                    clean=clean,
                    submitted_at=submitted_at,
                    uploader_id=user.id,
                    respondent_id=user.id if internal and not survey.anonymous else None,
                    collector_id=None if internal else user.id,
                    location_label=data.get("location_label") or "",
                    client_uuid=data["client_uuid"],
                    started_at=data.get("started_at"),
                    respondent_key_hash=key_hash,
                    **links,
                )
            )
    except IntegrityError:
        # The same device key arrived twice at once: the other request stored it.
        existing = _existing(charity, data["client_uuid"], survey.id, user)
        if existing is None:
            raise
        return {"id": existing.id, "client_uuid": data["client_uuid"], "duplicate": True}
    return {"id": response.id, "client_uuid": data["client_uuid"], "duplicate": False}


def sync_sync(charity, user, items: list[dict]) -> dict:
    """The device's queue, item by item: one bad response never holds back the others."""
    standing = standing_sync(user, charity)
    results = []
    for item in items:
        try:
            ack = submit_sync(charity, user, item["survey_id"], item, standing)
            results.append(
                {
                    "client_uuid": item["client_uuid"],
                    "status": "duplicate" if ack["duplicate"] else "created",
                    "response_id": ack["id"],
                }
            )
        except SurveyError as exc:
            results.append(
                {
                    "client_uuid": item["client_uuid"],
                    "status": "rejected",
                    "error": exc.code,
                    "question_key": exc.question_key or None,
                }
            )
        except HTTPException as exc:
            # An id of another organization (or one deleted since): this item is refused, the rest go on.
            results.append({"client_uuid": item["client_uuid"], "status": "rejected", "error": str(exc.detail)})
    return {"results": results}


# ── photos and signatures ──


def _media_question(survey: Survey, question_key: str) -> dict | None:
    """The question in any version of the survey (a device may fill an older one)."""
    for definition in (
        SurveyVersion.objects.filter(survey=survey).order_by("-number").values_list("definition", flat=True)
    ):
        for _, question in questions_of(definition):
            if question["key"] == question_key and question["type"] in MEDIA_TYPES:
                return question
    return None


def may_upload(standing: Standing, survey: Survey) -> bool:
    """Those who may answer or collect it; managers too (they try a survey, a draft included, before it opens)."""
    return bool(standing.modes(survey)) or (standing.is_staff and standing.access.can(MANAGE))


def media_allowed_sync(charity, user, survey_id) -> None:
    """Checked before the upload pipeline runs: only people who may answer or collect this survey upload."""
    survey = Survey.objects.filter(charity=charity, id=survey_id).first()
    if survey is None:
        raise SurveyError("not_found", 404)
    if not may_upload(standing_sync(user, charity), survey):
        raise SurveyError("not_allowed", 403)


def store_media_sync(charity, user, survey_id, question_key: str, client_media_id, upload: dict) -> tuple[dict, bool]:
    """Keep a checked photo/signature for a response still to come; the same `client_media_id` again returns the
    first upload (a retry after a lost answer)."""
    from django.core.files.base import ContentFile

    survey = Survey.objects.filter(charity=charity, id=survey_id).first()
    if survey is None:
        raise SurveyError("not_found", 404)
    if not may_upload(standing_sync(user, charity), survey):
        raise SurveyError("not_allowed", 403)
    existing = SurveyMedia.objects.filter(charity=charity, uploaded_by=user, client_media_id=client_media_id).first()
    if existing is not None:
        return {"media_id": existing.id, "client_media_id": client_media_id}, False
    question = _media_question(survey, question_key)
    if question is None:
        raise SurveyError("invalid_answer", 400, question_key)
    row = SurveyMedia(
        charity=charity,
        survey=survey,
        question_key=question_key,
        kind=question["type"],
        content_type=upload["content_type"],
        size=upload["size"],
        is_sensitive=question["sensitive"],
        client_media_id=client_media_id,
        uploaded_by=user,
    )
    row.file.save(upload["filename"], ContentFile(upload["content"]), save=False)
    try:
        context = (
            change_context.nested(source=change_context.Source.SYSTEM, actor_id=None, label="survey_anonymous")
            if survey.anonymous
            else contextlib.nullcontext()
        )
        with transaction.atomic(), context:
            row.save()
    except IntegrityError:
        row.file.delete(save=False)
        existing = SurveyMedia.objects.get(charity=charity, uploaded_by=user, client_media_id=client_media_id)
        return {"media_id": existing.id, "client_media_id": client_media_id}, False
    return {"media_id": row.id, "client_media_id": client_media_id}, True
