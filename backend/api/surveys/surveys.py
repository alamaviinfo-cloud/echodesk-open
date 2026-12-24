"""Survey CRUD, distribution settings, versioning and the open/close lifecycle (sync; called through sync_to_async).

Versioning: a version that has no response yet is edited in place; once a response points at it, saving the
questions creates the next version, so old responses keep the questions they were given.
"""

from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from fastapi import HTTPException

from api.scoping import INVALID_REFERENCE, ensure_rows_sync
from apps.surveys.models import Survey, SurveyCollector, SurveyVersion, new_public_token

from . import definition as definitions
from .errors import SurveyError
from .templates import starter

TITLE_MAX = 200
INTRO_MAX = 2000
CONSENT_MAX = 5000

DEFAULT_CONSENT = {
    "tr": (
        "{charity} bu ankette verdiğiniz yanıtları yalnızca çalışmalarını değerlendirmek ve geliştirmek amacıyla "
        "işler; yanıtlarınız üçüncü kişilerle paylaşılmaz. Kişisel verilerinizle ilgili haklarınız için kurumla iletişime "
        "geçebilirsiniz. Ankete katılmak isteğe bağlıdır."
    ),
    "en": (
        "{charity} processes your answers to this survey only to evaluate and improve its work; they are not shared "
        "with third parties. You can contact the organization about your data protection rights. Taking part is "
        "voluntary."
    ),
    "ar": (
        "تعالج {charity} إجاباتك على هذا الاستبيان فقط لتقييم عملها وتحسينه، ولا تُشارك مع أطراف ثالثة. يمكنك التواصل "
        "مع المنظمة بشأن حقوقك في حماية البيانات. المشاركة طوعية."
    ),
}
DEFAULT_THANK_YOU = {
    "tr": "Teşekkür ederiz, yanıtlarınız kaydedildi.",
    "en": "Thank you, your answers have been recorded.",
    "ar": "شكراً لك، تم تسجيل إجاباتك.",
}


def _error(code: str, status: int = 400, key: str = "") -> SurveyError:
    return SurveyError(code, status, key)


def not_found() -> SurveyError:
    return SurveyError("not_found", 404)


def survey_qs(charity):
    return Survey.objects.filter(charity=charity).select_related("charity", "created_by")


def get_survey(charity, survey_id, *, for_update: bool = False) -> Survey:
    qs = survey_qs(charity)
    if for_update:
        qs = Survey.objects.select_for_update().filter(charity=charity)
    survey = qs.filter(id=survey_id).first()
    if survey is None:
        raise not_found()
    return survey


def list_sync(charity, status: str | None, purpose: str | None, q: str) -> list[Survey]:
    qs = survey_qs(charity).annotate(
        response_total=Count("responses", distinct=True),
        last_response_at=Max("responses__received_at"),
        version_number=Max("versions__number"),
    )
    if status:
        qs = qs.filter(status=status)
    if purpose:
        qs = qs.filter(purpose=purpose)
    if q.strip():
        needle = q.strip()
        qs = qs.filter(Q(title__icontains=needle))
    return list(qs.order_by("-created_at"))


# ── texts ──


def _texts(raw, limit: int, default_language: str, *, required: bool = False) -> dict:
    try:
        texts = definitions.localized(raw, limit=limit)
    except definitions.DefinitionError as exc:
        raise SurveyError(exc.code, 400, exc.key) from None
    if required and not texts.get(default_language):
        raise _error("title_required")
    return texts


def default_texts(charity) -> dict:
    return {
        "consent_text": {lang: text.format(charity=charity.name) for lang, text in DEFAULT_CONSENT.items()},
        "thank_you": dict(DEFAULT_THANK_YOU),
    }


# ── create ──


def _create_languages(charity, languages, default_language) -> tuple[list[str], str]:
    """What the caller did not say follows the organization's language, else English."""
    if not default_language:
        own = charity.default_locale if charity.default_locale in definitions.LANGUAGES else "en"
        default_language = own if not languages or own in languages else languages[0]
    return languages or [default_language], default_language


def create_sync(charity, user, data: dict) -> Survey:
    try:
        languages, default_language = definitions.check_languages(
            *_create_languages(charity, data.get("languages"), data.get("default_language"))
        )
        initial = definitions.normalize(starter(data["template"]), languages, default_language)
    except definitions.DefinitionError as exc:
        raise SurveyError(exc.code, 400, exc.key) from None
    title = _texts(data["title"], TITLE_MAX, default_language, required=True)
    with transaction.atomic():
        survey = Survey.objects.create(
            charity=charity,
            title=title,
            purpose=data["purpose"],
            languages=languages,
            default_language=default_language,
            internal_enabled=data["purpose"] == Survey.Purpose.INTERNAL,
            field_enabled=data["purpose"] in (Survey.Purpose.NEEDS_ASSESSMENT, Survey.Purpose.PDM),
            created_by=user,
            **default_texts(charity),
        )
        SurveyVersion.objects.create(survey=survey, number=1, definition=initial, created_by=user)
    return survey


# ── settings ──


def _check_references(charity, data: dict) -> None:
    from apps.rbac.models import Role
    from apps.teams.models import Team

    if data.get("audience_role_ids"):
        ensure_rows_sync(Role, charity.id, data["audience_role_ids"])
    if data.get("audience_team_ids"):
        ensure_rows_sync(Team, charity.id, data["audience_team_ids"])


def _check_collectors(charity, user_ids) -> None:
    """Enumerators are active members of the organization."""
    from apps.tenants.models import Membership

    wanted = {str(user_id) for user_id in user_ids}
    found = {
        str(user_id)
        for user_id in Membership.objects.filter(
            charity=charity, user_id__in=wanted, status=Membership.Status.ACTIVE
        ).values_list("user_id", flat=True)
    }
    if found != wanted:
        raise HTTPException(status_code=400, detail=INVALID_REFERENCE)


def _set_collectors(survey: Survey, user_ids, actor) -> None:
    wanted = {str(user_id) for user_id in user_ids}
    current = {str(row.user_id): row for row in SurveyCollector.objects.filter(survey=survey)}
    # Row by row, so the change history records who was assigned or taken off.
    for user_id, row in current.items():
        if user_id not in wanted:
            row.delete()
    for user_id in wanted - set(current):
        SurveyCollector.objects.create(survey=survey, user_id=user_id, assigned_by=actor)


TEXT_FIELDS = {"description": INTRO_MAX, "thank_you": INTRO_MAX, "consent_text": CONSENT_MAX}
PLAIN_FIELDS = (
    "purpose",
    "internal_enabled",
    "field_enabled",
    "public_enabled",
    "anonymous",
    "one_response_per_person",
    "link_beneficiary",
    "opens_at",
    "closes_at",
    "retention_days",
)


def _apply_settings(survey: Survey, data: dict) -> None:
    if "title" in data and data["title"] is not None:
        survey.title = _texts(data["title"], TITLE_MAX, survey.default_language, required=True)
    for name, limit in TEXT_FIELDS.items():
        if name in data:
            setattr(survey, name, _texts(data[name] or {}, limit, survey.default_language))
    for name in PLAIN_FIELDS:
        if name in data and (data[name] is not None or name in ("opens_at", "closes_at", "retention_days")):
            setattr(survey, name, data[name])
    for name in ("audience_role_ids", "audience_team_ids"):
        if name in data:
            setattr(survey, name, [str(value) for value in data[name] or []])


def _check_settings(survey: Survey) -> None:
    if survey.opens_at and survey.closes_at and survey.opens_at >= survey.closes_at:
        raise _error("invalid_dates")
    if survey.public_enabled and definitions.has_media(current_definition(survey)):
        raise _error("media_not_public")
    if survey.public_enabled and not (survey.consent_text or {}).get(survey.default_language):
        survey.consent_text = {**default_texts(survey.charity)["consent_text"], **(survey.consent_text or {})}


def current_definition(survey: Survey) -> dict:
    return survey.versions.order_by("-number").values_list("definition", flat=True).first() or {"sections": []}


def update_sync(charity, user, survey_id, data: dict) -> Survey:
    _check_references(charity, data)
    if data.get("collector_ids") is not None:
        _check_collectors(charity, data["collector_ids"])
    with transaction.atomic():
        survey = get_survey(charity, survey_id, for_update=True)
        _apply_settings(survey, data)
        _check_settings(survey)
        survey.save()
        if data.get("collector_ids") is not None:
            _set_collectors(survey, data["collector_ids"], user)
    return get_survey(charity, survey_id)


# ── questions (versions) ──


def save_definition_sync(charity, user, survey_id, data: dict) -> tuple[Survey, bool]:
    """Store the questions; returns the survey and whether a new version was made."""
    with transaction.atomic():
        survey = get_survey(charity, survey_id, for_update=True)
        languages = data.get("languages") or survey.languages
        default_language = data.get("default_language") or survey.default_language
        try:
            languages, default_language = definitions.check_languages(languages, default_language)
            normalized = definitions.normalize(
                data["definition"], languages, default_language, public=survey.public_enabled
            )
        except definitions.DefinitionError as exc:
            raise SurveyError(exc.code, 400, exc.key) from None
        if not (survey.title or {}).get(default_language):
            raise _error("title_required")
        survey.languages, survey.default_language = languages, default_language
        survey.save(update_fields=["languages", "default_language", "updated_at"])
        version = SurveyVersion.objects.select_for_update().filter(survey=survey).order_by("-number").first()
        # Devices may hold the questions of an opened survey (offline copies): once opened, every save is a new
        # version, so a response filled with the old one is still read with the questions it was given.
        created = survey.status != Survey.Status.DRAFT or version.responses.exists()
        if created:
            _check_keys_keep_meaning(version.definition, normalized)
        if created:
            SurveyVersion.objects.create(
                survey=survey, number=version.number + 1, definition=normalized, created_by=user
            )
        else:
            version.definition = normalized
            version.save(update_fields=["definition", "updated_at"])
    return get_survey(charity, survey_id), created


def _shape(question: dict) -> tuple:
    """What a key's answers mean: results combine versions by key, so this may not change under the same key."""
    kind = question["type"]
    if kind == "rating":
        return kind, question["scale_min"], question["scale_max"]
    if kind == "likert":
        return kind, tuple(option["value"] for option in question["options"])
    return (kind,)


def _check_keys_keep_meaning(old: dict, new: dict) -> None:
    before = {q["key"]: _shape(q) for _, q in definitions.questions_of(old)}
    for _, question in definitions.questions_of(new):
        if question["key"] in before and before[question["key"]] != _shape(question):
            raise SurveyError("key_meaning_changed", 400, question["key"])


# ── lifecycle ──


def open_sync(charity, survey_id) -> Survey:
    with transaction.atomic():
        survey = get_survey(charity, survey_id, for_update=True)
        definition = current_definition(survey)
        if not definitions.question_count(definition):
            raise _error("no_questions")
        if not (survey.internal_enabled or survey.field_enabled or survey.public_enabled):
            raise _error("no_mode")
        _check_settings(survey)
        survey.status = Survey.Status.OPEN
        survey.closed_at = None
        survey.save()
    return get_survey(charity, survey_id)


def close_sync(charity, survey_id) -> Survey:
    with transaction.atomic():
        survey = get_survey(charity, survey_id, for_update=True)
        if survey.status != Survey.Status.CLOSED:
            survey.status = Survey.Status.CLOSED
            survey.closed_at = timezone.now()
            survey.save()
    return get_survey(charity, survey_id)


def regenerate_token_sync(charity, survey_id) -> Survey:
    with transaction.atomic():
        survey = get_survey(charity, survey_id, for_update=True)
        survey.public_token = new_public_token()
        survey.save()
    return get_survey(charity, survey_id)


COPIED_FIELDS = (
    "description",
    "thank_you",
    "consent_text",
    "purpose",
    "languages",
    "default_language",
    "internal_enabled",
    "audience_role_ids",
    "audience_team_ids",
    "field_enabled",
    "public_enabled",
    "anonymous",
    "one_response_per_person",
    "link_beneficiary",
    "retention_days",
)


def duplicate_sync(charity, user, survey_id) -> Survey:
    source = get_survey(charity, survey_id)
    with transaction.atomic():
        title = {lang: f"{text} (2)"[:TITLE_MAX] for lang, text in (source.title or {}).items()}
        copy = Survey.objects.create(
            charity=charity, title=title, created_by=user, **{name: getattr(source, name) for name in COPIED_FIELDS}
        )
        SurveyVersion.objects.create(survey=copy, number=1, definition=current_definition(source), created_by=user)
        for row in SurveyCollector.objects.filter(survey=source):
            SurveyCollector.objects.create(survey=copy, user_id=row.user_id, assigned_by=user)
    return get_survey(charity, copy.id)


def delete_sync(charity, survey_id) -> None:
    survey = get_survey(charity, survey_id)
    with transaction.atomic():
        # Responses and their photos/signatures go too (their files after commit: apps.files.stored_files).
        survey.delete()
