"""The public side: show a form, take a submission, answer a status check.

A submission is processed in one transaction under a history context
(source system, no actor, label `application_form`), so the change history
shows the records it created as coming from the public form.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from django.db import transaction
from fastapi import HTTPException

from api.applications import matching, notices, notify, records, security, uploads
from api.applications.access import modules_on
from api.applications.answers import collect
from api.utils import build_media_url
from apps.applications import translations
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.beneficiaries.models import Beneficiary
from apps.history import context as change_context
from apps.modules import gate

HISTORY_LABEL = "application_form"
PUBLIC_STATUS = {
    ApplicationSubmission.Status.NEW: "received",
    # A match with an existing record is the charity's business, not the applicant's.
    ApplicationSubmission.Status.DUPLICATE: "received",
    ApplicationSubmission.Status.ACCEPTED: "accepted",
    ApplicationSubmission.Status.REJECTED: "closed",
}


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="error.applications.form_not_found")


def form_is_open(form: ApplicationForm) -> bool:
    access = gate.charity_access_sync(form.charity_id)
    return access.exists and not access.blocked and modules_on(form.kind, access.modules)


def open_form_sync(token: str) -> ApplicationForm:
    form = (
        ApplicationForm.objects.select_related("charity")
        .prefetch_related("fields")
        .filter(public_token=token, is_active=True)
        .first()
    )
    if form is None or not form_is_open(form):
        raise _not_found()
    return form


def form_language(form: ApplicationForm, wanted: str | None) -> str:
    """The language the applicant actually reads the form in (the e-mails follow it): the one asked for when the form
    has it, else English when the form has that (the fallback the texts take), else the form's own."""
    if wanted == form.language:
        return wanted
    if wanted in translations.LANGUAGES:
        if translations.has_language(form.translations, wanted):
            return wanted
        if translations.has_language(form.translations, translations.FALLBACK):
            return translations.FALLBACK
    return form.language


def form_text(form: ApplicationForm, key: str, lang: str) -> str:
    return translations.pick(form.translations, lang, key, getattr(form, key), form.language)


def available_languages(form: ApplicationForm) -> list[str]:
    """The form's own language and those it has a translated title for."""
    others = [lang for lang in translations.LANGUAGES if translations.has_language(form.translations, lang)]
    return list(dict.fromkeys([form.language, *others]))


def _public_field(f, lang: str, base_lang: str) -> dict:
    return {
        "id": f.id,
        "label": translations.pick(f.translations, lang, "label", f.label, base_lang),
        "help_text": translations.pick(f.translations, lang, "help_text", f.help_text, base_lang),
        "field_type": f.field_type,
        "options": f.options or [],
        "option_labels": translations.option_labels(f.translations, lang, f.options or [], base_lang),
        "required": f.required,
        "maps_to": f.maps_to,
    }


def public_form_out(form: ApplicationForm, wanted_language: str | None = None) -> dict:
    charity = form.charity
    lang = form_language(form, wanted_language)
    return {
        "kind": form.kind,
        "language": lang,
        "languages": available_languages(form),
        "title": form_text(form, "title", lang),
        "intro": form_text(form, "intro", lang),
        "consent_text": form_text(form, "consent_text", lang),
        "charity_name": charity.name,
        "charity_logo_url": build_media_url(charity.logo.url) if charity.logo else "",
        "charity_privacy_url": charity.privacy_policy_url,
        "charity_color": charity.primary_color or "",
        "fields": [_public_field(f, lang, form.language) for f in form.fields.all()],
        "ticket": security.issue_ticket(form.public_token),
        "limits": {
            "max_file_mb": uploads.MAX_FILE_BYTES // (1024 * 1024),
            "max_files": uploads.MAX_FILES,
            "accepted_types": uploads.ACCEPTED_TYPES,
        },
    }


@dataclass
class Submission:
    answers: dict
    consent: bool
    ticket: str
    uploads: list = field(default_factory=list)
    ip: str = ""
    user_agent: str = ""
    # The language the applicant read the form in (tr / en / ar; anything else = the form's own).
    language: str = ""


def _unique_reference_code() -> str:
    while True:
        code = security.new_reference_code()
        if not ApplicationSubmission.objects.filter(reference_code=code).exists():
            return code


def _place(form: ApplicationForm, collected) -> dict:
    """Find the person among the records or create them; returns the submission's record fields."""
    charity = form.charity
    if form.kind == ApplicationForm.Kind.VOLUNTEER:
        match = matching.find_volunteer(charity, collected.email, collected.phone)
        if match:
            return {"volunteer_id": match.record_id, "duplicate_reason": match.reason}
        volunteer = records.create_volunteer(charity, collected)
        return {"volunteer_id": volunteer.id, "created_record": True}
    match = matching.find_beneficiary(charity, collected.mapped)
    if match:
        household_id = Beneficiary.objects.filter(id=match.record_id).values_list("household_id", flat=True).first()
        return {"beneficiary_id": match.record_id, "household_id": household_id, "duplicate_reason": match.reason}
    beneficiary, household = records.create_beneficiary(charity, collected)
    return {"beneficiary_id": beneficiary.id, "household_id": household.id, "created_record": True}


def _keep_off_application(collected, created: bool) -> None:
    """A sensitive value written onto a new record lives there only (one copy, never in the history)."""
    if not created:
        return
    for answer in collected.answers:
        if answer["sensitive"] and answer["maps_to"] and answer["value"] not in (None, "", []):
            answer.update(value=None, on_record=True)


def _store_files(form, collected, upload_list, placed: dict, reference_code: str) -> list[dict]:
    by_field = {a["field_id"]: a for a in collected.answers}
    stored = []
    for upload in upload_list:
        answer = by_field[upload.field_id]
        # Documents from people asking for aid (ID copies, reports) are always sensitive.
        sensitive = answer["sensitive"] or form.kind == ApplicationForm.Kind.BENEFICIARY
        # The answer names the file, so it is hidden together with it.
        answer["sensitive"] = sensitive
        charity_file = uploads.store(
            form.charity,
            upload,
            sensitive=sensitive,
            note=f"{form.title} · {reference_code} · {answer['label']}",
            volunteer_id=placed.get("volunteer_id"),
            beneficiary_id=placed.get("beneficiary_id"),
        )
        meta = {
            "field_id": upload.field_id,
            "label": answer["label"],
            "file_id": str(charity_file.id),
            "name": charity_file.name,
            "size": charity_file.size,
            "mime_type": charity_file.mime_type,
            "sensitive": sensitive,
        }
        answer["value"] = [*(answer["value"] or []), {"file_id": meta["file_id"], "name": meta["name"]}]
        stored.append(meta)
    return stored


def _contact_hashes(collected) -> dict:
    return {
        "contact_phone_hash": security.contact_hash("phone", security.normalize_phone(collected.phone)),
        "contact_email_hash": security.contact_hash("email", collected.email.strip().lower()),
    }


def submit_sync(token: str, data: Submission) -> dict:
    form = open_form_sync(token)
    problem = security.ticket_problem(data.ticket, form.public_token)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    if not data.consent:
        raise HTTPException(status_code=400, detail="error.applications.consent_required")
    fields = list(form.fields.all())
    file_counts: dict[str, int] = {}
    for upload in data.uploads:
        file_counts[upload.field_id] = file_counts.get(upload.field_id, 0) + 1
    collected = collect(fields, data.answers, file_counts)
    lang = form_language(form, data.language)
    return _store_submission(
        form,
        collected,
        data.uploads,
        # The text the applicant read and ticked, in their language.
        consent_text=form_text(form, "consent_text", lang),
        consent_at=datetime.now(timezone.utc),
        ip_hash=security.ip_hash(data.ip),
        user_agent=data.user_agent,
        language=lang,
    )


def _store_submission(
    form: ApplicationForm,
    collected,
    upload_list,
    *,
    consent_text: str,
    consent_at,
    ip_hash: str,
    user_agent: str,
    language: str,
) -> dict:
    with (
        transaction.atomic(),
        change_context.nested(source=change_context.Source.SYSTEM, actor_id=None, label=HISTORY_LABEL),
    ):
        placed = _place(form, collected)
        reference_code = _unique_reference_code()
        stored_files = _store_files(form, collected, upload_list, placed, reference_code)
        _keep_off_application(collected, placed.get("created_record", False))
        submission = ApplicationSubmission.objects.create(
            charity=form.charity,
            form=form,
            kind=form.kind,
            form_title=form.title,
            reference_code=reference_code,
            applicant_name=collected.applicant_name[:300],
            answers=collected.answers,
            files=stored_files,
            status=(
                ApplicationSubmission.Status.NEW
                if placed.get("created_record")
                else ApplicationSubmission.Status.DUPLICATE
            ),
            consent_at=consent_at,
            consent_text=consent_text,
            ip_hash=ip_hash,
            user_agent=(user_agent or "")[:300],
            language=language,
            **_contact_hashes(collected),
            **placed,
        )
        notify.application_received(form, submission)
        # Last in the transaction: the per-address mail limit is spent only once nothing else can fail.
        notices.submitted(submission)
    return {
        "reference_code": reference_code,
        "thank_you_text": form_text(form, "thank_you_text", language),
        "status_contact": "phone" if collected.phone else ("email" if collected.email else ""),
    }


# ── status check ──


def status_sync(code: str, phone: str, email: str) -> dict | None:
    """Status + organization only; None (→ the same 404) for an unknown code or a wrong contact."""
    normalized = security.normalize_reference_code(code)
    submission = (
        ApplicationSubmission.objects.select_related("charity").filter(reference_code=normalized).first()
        if normalized
        else None
    )
    if phone:
        expected = submission.contact_phone_hash if submission else ""
        given = security.contact_hash("phone", security.normalize_phone(phone))
    else:
        expected = submission.contact_email_hash if submission else ""
        given = security.contact_hash("email", (email or "").strip().lower())
    if not security.same_hash(expected, given) or submission is None:
        return None
    charity = submission.charity
    return {
        "status": PUBLIC_STATUS[submission.status],
        "charity_name": charity.name,
        "charity_logo_url": build_media_url(charity.logo.url) if charity.logo else "",
        "submitted_on": submission.created_at.date(),
    }
