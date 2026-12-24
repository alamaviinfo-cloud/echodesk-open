"""The public link (no login): show an open survey, take a response.

A response is stored in one transaction under a history context (source system, no actor, label
`survey_link`). Who answered is never stored; one-response-per-person keeps a keyed hash of the device key the
page made (best effort for an anonymous public: a new browser is a new person).
"""

from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from api.utils import build_media_url
from apps.history import context as change_context
from apps.modules import gate
from apps.surveys.models import Survey, SurveyResponse, SurveyVersion

from . import collect, security
from .definition import text_in
from .errors import SurveyError
from .serialize import current_version

HISTORY_LABEL = "survey_link"
MODULE = "surveys"


def _not_found() -> SurveyError:
    return SurveyError("not_found", 404)


def survey_is_open(survey: Survey) -> bool:
    access = gate.charity_access_sync(survey.charity_id)
    if not (access.exists and not access.blocked and MODULE in access.modules):
        return False
    return survey.public_enabled and collect.taking_now(survey, timezone.now())


def open_survey_sync(token: str) -> Survey:
    survey = Survey.objects.select_related("charity").filter(public_token=token).first()
    if survey is None or not survey_is_open(survey):
        raise _not_found()
    return survey


def public_out(survey: Survey) -> dict:
    charity = survey.charity
    version = current_version(survey)
    return {
        "title": survey.title or {},
        "description": survey.description or {},
        "thank_you": survey.thank_you or {},
        "consent_text": survey.consent_text or {},
        "languages": survey.languages,
        "default_language": survey.default_language,
        "anonymous": survey.anonymous,
        "one_response_per_person": survey.one_response_per_person,
        "charity_name": charity.name,
        "charity_logo_url": build_media_url(charity.logo.url) if charity.logo else "",
        "charity_privacy_url": charity.privacy_policy_url,
        "version": {"id": version.id, "number": version.number, "definition": version.definition},
        "ticket": security.issue_ticket(survey.public_token),
    }


def public_survey_sync(token: str) -> dict:
    return public_out(open_survey_sync(token))


@dataclass
class PublicSubmission:
    version_id: object
    language: str
    answers: dict
    consent: bool
    ticket: str
    respondent_key: str = ""
    client_uuid: object = None
    ip: str = ""
    user_agent: str = ""


def _respondent_key_hash(survey: Survey, key: str) -> str:
    key = (key or "").strip()
    if survey.one_response_per_person and not 16 <= len(key) <= 64:
        raise SurveyError("invalid_answer", 400)
    hashed = security.respondent_hash(survey.id, key) if key else ""
    if survey.one_response_per_person and hashed:
        if SurveyResponse.objects.filter(survey=survey, respondent_key_hash=hashed).exists():
            raise SurveyError("already_answered", 409)
    return hashed


def submit_sync(token: str, data: PublicSubmission) -> dict:
    survey = open_survey_sync(token)
    problem = security.ticket_problem(data.ticket, survey.public_token)
    if problem:
        raise SurveyError(problem, 400)
    if not data.consent:
        raise SurveyError("consent_required", 400)
    if (
        data.client_uuid
        and SurveyResponse.objects.filter(charity=survey.charity, survey=survey, client_uuid=data.client_uuid).exists()
    ):
        # The page sent the same response again (a double tap, a retry after a lost answer): stored once.
        return {"thank_you": survey.thank_you or {}}
    version = SurveyVersion.objects.filter(survey=survey, id=data.version_id).first()
    if version is None:
        raise SurveyError("version_mismatch", 400)
    clean = collect.answers_or_error(version, data.answers)
    if clean.media:
        # A public link never takes files (the builder refuses photo/signature questions on public surveys).
        raise SurveyError("media_not_public", 400, next(iter(clean.media)))
    if not security.claim_ticket(data.ticket):
        raise SurveyError("invalid_ticket", 400)
    language = collect.language_of(survey, data.language)
    now = timezone.now()
    try:
        with (
            transaction.atomic(),
            change_context.nested(source=change_context.Source.SYSTEM, actor_id=None, label=HISTORY_LABEL),
        ):
            Survey.objects.select_for_update().filter(id=survey.id).first()
            collect.record_sync(
                collect.NewResponse(
                    survey=survey,
                    version=version,
                    channel=SurveyResponse.Channel.PUBLIC,
                    language=language,
                    clean=clean,
                    submitted_at=now,
                    client_uuid=data.client_uuid,
                    respondent_key_hash=_respondent_key_hash(survey, data.respondent_key),
                    consent_at=now,
                    consent_text=text_in(survey.consent_text, language, survey.default_language),
                    ip_hash=security.ip_hash(data.ip),
                    user_agent=data.user_agent,
                )
            )
    except IntegrityError:
        # The same response twice at the same moment: the other request stored it.
        if not data.client_uuid:
            raise
        if not SurveyResponse.objects.filter(
            charity=survey.charity, client_uuid=data.client_uuid, survey=survey
        ).exists():
            # The key belongs to another survey's response.
            raise SurveyError("duplicate_key", 409) from None
    return {"thank_you": survey.thank_you or {}}
