"""Surveys and responses as the API shows them (sync; called through sync_to_async)."""

from django.db.models import Count, Max

from apps.orphans import shield
from apps.surveys.models import Survey, SurveyCollector, SurveyMedia, SurveyResponse, SurveyVersion

from .access import MANAGE, SurveyAccess
from .definition import MEDIA_TYPES, questions_of
from .media import LINK_KIND

BLANK_SECTION = {"key": "s_1", "title": {}, "description": {}, "show_if": None, "questions": []}


def user_name(user) -> str:
    if user is None:
        return ""
    return f"{user.first_name} {user.last_name}".strip() or user.email


def person(user) -> dict | None:
    return {"id": user.id, "name": user_name(user)} if user is not None else None


def current_version(survey: Survey) -> SurveyVersion:
    version = survey.versions.order_by("-number").first()
    if version is None:
        # Every survey is created with version 1; one made another way (the admin, a fixture) gets it here.
        version, _ = SurveyVersion.objects.get_or_create(
            survey=survey, number=1, defaults={"definition": {"sections": [BLANK_SECTION]}}
        )
    return version


def _version_counts(survey: Survey) -> list[dict]:
    rows = survey.versions.annotate(count=Count("responses")).order_by("-number")
    return [
        {"id": row.id, "number": row.number, "created_at": row.created_at, "response_count": row.count} for row in rows
    ]


def survey_out(survey: Survey, access: SurveyAccess) -> dict:
    version = current_version(survey)
    versions = _version_counts(survey)
    stats = survey.responses.aggregate(total=Count("id"), last=Max("received_at"))
    collectors = SurveyCollector.objects.filter(survey=survey).select_related("user").order_by("created_at")
    current_count = next((row["response_count"] for row in versions if row["id"] == version.id), 0)
    return {
        "id": survey.id,
        "title": survey.title or {},
        "description": survey.description or {},
        "thank_you": survey.thank_you or {},
        "consent_text": survey.consent_text or {},
        "purpose": survey.purpose,
        "status": survey.status,
        "languages": survey.languages,
        "default_language": survey.default_language,
        "internal_enabled": survey.internal_enabled,
        "audience_role_ids": survey.audience_role_ids or [],
        "audience_team_ids": survey.audience_team_ids or [],
        "field_enabled": survey.field_enabled,
        "collectors": [person(row.user) for row in collectors],
        "public_enabled": survey.public_enabled,
        # The link is a capability: only those who may share it get it.
        "public_token": survey.public_token if access.can(MANAGE) else "",
        "anonymous": survey.anonymous,
        "one_response_per_person": survey.one_response_per_person,
        "link_beneficiary": survey.link_beneficiary,
        "opens_at": survey.opens_at,
        "closes_at": survey.closes_at,
        "retention_days": survey.retention_days,
        "version": {
            "id": version.id,
            "number": version.number,
            "definition": version.definition,
            "created_at": version.created_at,
            "response_count": current_count,
        },
        "versions": versions,
        "response_count": stats["total"] or 0,
        "last_response_at": stats["last"],
        "created_at": survey.created_at,
        "updated_at": survey.updated_at,
        "created_by_name": user_name(survey.created_by),
    }


def list_item(survey: Survey) -> dict:
    return {
        "id": survey.id,
        "title": survey.title or {},
        "purpose": survey.purpose,
        "status": survey.status,
        "languages": survey.languages,
        "default_language": survey.default_language,
        "internal_enabled": survey.internal_enabled,
        "field_enabled": survey.field_enabled,
        "public_enabled": survey.public_enabled,
        "response_count": getattr(survey, "response_total", 0) or 0,
        "last_response_at": getattr(survey, "last_response_at", None),
        "version_number": getattr(survey, "version_number", 1) or 1,
        "created_at": survey.created_at,
    }


# ── responses ──


def _media_out(media: SurveyMedia | None) -> dict | None:
    from apps.uploads import links

    if media is None:
        return None
    return {"media_id": str(media.id), "url": links.mint(LINK_KIND, media.id), "mime": media.content_type}


def answers_out(response: SurveyResponse, definition: dict, sees_sensitive: bool, media_by_id: dict) -> dict:
    """Answers keyed by question; a sensitive answer is `{hidden: true}` for people without the permission."""
    out = dict(response.answers or {})
    for key, value in (response.sensitive_answers or {}).items():
        out[key] = value if sees_sensitive else {"hidden": True}
    types = {question["key"]: question["type"] for _, question in questions_of(definition)}
    for key, value in list(out.items()):
        if types.get(key) in MEDIA_TYPES and isinstance(value, dict) and "media_id" in value:
            out[key] = _media_out(media_by_id.get(value["media_id"])) or {"media_id": value["media_id"], "url": ""}
    return out


def _beneficiary(record, named: bool) -> dict | None:
    # A child with an orphan file is no linked record outside the orphan module (apps/orphans/shield.py).
    if record is None or shield.hides(record):
        return None
    return {"id": record.id, "name": record.full_name if named else ""}


def _household(record, named: bool) -> dict | None:
    if record is None:
        return None
    return {"id": record.id, "name": (record.head_name or record.code or "") if named else ""}


def response_row(response: SurveyResponse, access: SurveyAccess, media_by_id: dict) -> dict:
    return {
        "id": response.id,
        "version_number": response.version.number,
        "channel": response.channel,
        "submitted_at": response.submitted_at,
        "received_at": response.received_at,
        "language": response.language,
        "collector": person(response.collector),
        # Who answered an internal survey: only for those who run surveys.
        "respondent": person(response.respondent) if access.can(MANAGE) else None,
        "beneficiary": _beneficiary(response.beneficiary, access.sees_beneficiaries),
        "household": _household(response.household, access.sees_beneficiaries),
        "location_label": response.location_label,
        "latitude": response.latitude,
        "longitude": response.longitude,
        "answers": answers_out(response, response.version.definition, access.sees_sensitive, media_by_id),
    }


RESPONSE_RELATIONS = ("version", "collector", "respondent", "beneficiary", "beneficiary__orphan_file", "household")


def media_for(responses) -> dict:
    ids = [response.id for response in responses]
    return {str(media.id): media for media in SurveyMedia.objects.filter(response_id__in=ids)}
