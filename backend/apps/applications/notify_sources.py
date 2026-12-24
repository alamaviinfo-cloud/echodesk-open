"""What the volunteer application rules read, at send time (`apps/applications/autonotify.py`).

Two record kinds: a volunteer form (`applications.form`, a scope staff may override the rules for) and a volunteer
application (`applications.application`). Personal data (name, e-mail) is read here when a mail goes, never stored
in a rule or the send log: the applicant from the volunteer record the application belongs to (the address staff
keep up to date), else from the application's own answers; staff from their accounts.
"""

import uuid
from datetime import datetime

from django.utils import timezone

from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.applications.translations import pick
from apps.autonotify import staff
from apps.autonotify.contracts import Recipient
from apps.autonotify.times import local
from apps.mailer.services import format_date

VOLUNTEER = ApplicationForm.Kind.VOLUNTEER
REVIEWABLE = (ApplicationSubmission.Status.NEW, ApplicationSubmission.Status.DUPLICATE)
# Volunteer statuses an accepted application sends the welcome for (never a rejected or risk record).
WELCOMED = ("approved", "active")
APPLICANT_PREFIX = "applications.application:"

DETAIL_LABELS = {
    "form": {"tr": "Form", "en": "Form", "ar": "الاستمارة"},
    "code": {"tr": "Başvuru kodu", "en": "Reference code", "ar": "رمز الطلب"},
    "date": {"tr": "Başvuru tarihi", "en": "Applied on", "ar": "تاريخ التقديم"},
}


def _uuids(ids) -> list[uuid.UUID]:
    found = []
    for raw in ids:
        try:
            found.append(uuid.UUID(str(raw)))
        except ValueError, TypeError, AttributeError:
            continue
    return found


def _applications(charity):
    return ApplicationSubmission.objects.filter(charity=charity, kind=VOLUNTEER).select_related(
        "charity", "form", "volunteer"
    )


# ── load ──


def load_forms(charity, ids) -> dict:
    rows = ApplicationForm.objects.filter(charity=charity, kind=VOLUNTEER, id__in=_uuids(ids)).select_related("charity")
    return {str(form.pk): form for form in rows}


def load_applications(charity, ids) -> dict:
    return {str(row.pk): row for row in _applications(charity).filter(id__in=_uuids(ids))}


def application_candidates(charity, anchor_key: str, start: datetime, end: datetime):
    rows = _applications(charity).filter(status__in=REVIEWABLE)
    if anchor_key == "received":
        return rows.filter(created_at__gte=start, created_at__lte=end)
    if anchor_key == "documents_requested":
        return rows.filter(missing_documents_at__gte=start, missing_documents_at__lte=end).exclude(missing_documents="")
    return rows.none()


def scopes(application) -> list[tuple[str, str]]:
    return [("applications.form", str(application.form_id))] if application.form_id else []


# ── anchors ──


def received_at(application):
    return application.created_at


def documents_requested_at(application):
    return application.missing_documents_at if (application.missing_documents or "").strip() else None


# ── audiences ──


def _answer(application, key: str) -> str:
    for answer in application.answers or []:
        if answer.get("maps_to") == key and not answer.get("on_record"):
            value = answer.get("value")
            return str(value).strip() if value not in (None, "") else ""
    return ""


def _contact(application) -> tuple[str, str]:
    """(name, e-mail): the volunteer record's when the application made it or matched it by e-mail (the address staff
    keep up to date), else what was typed — a match by phone alone may be another person sharing the number."""
    volunteer = application.volunteer if application.volunteer_id else None
    same_person = application.created_record or application.duplicate_reason == "email"
    if same_person and volunteer is not None and not volunteer.is_deleted and volunteer.email:
        return volunteer.full_name, volunteer.email
    return application.applicant_name, _answer(application, "email")


def applicant(application) -> list[Recipient]:
    name, email = _contact(application)
    if not email:
        return []
    # E-mail consent: the address was given for this application (no record either way); transactional rules go
    # regardless, the reminder honours the opt-out lists.
    return [Recipient(ref=f"{APPLICANT_PREFIX}{application.pk}", name=name, email=email, locale=application.language)]


def awaiting_documents(application) -> list[Recipient]:
    """The applicant while staff wait for documents from them (asked, not cleared, not decided yet)."""
    if application.status not in REVIEWABLE or not (application.missing_documents or "").strip():
        return []
    return applicant(application)


def _reviewer_users(charity, form) -> list:
    from api.applications.notify import editors, recipients

    return recipients(form) if form is not None else editors(charity, VOLUNTEER)


def reviewers(application) -> list[Recipient]:
    """Who decides volunteer applications: the form's chosen people, else everyone with `volunteers.edit`."""
    return [staff.recipient(user) for user in _reviewer_users(application.charity, application.form)]


def reviewers_waiting(application) -> list[Recipient]:
    """The reviewers while the application is still undecided."""
    return reviewers(application) if application.status in REVIEWABLE else []


def form_reviewers(form) -> list[Recipient]:
    return [staff.recipient(user) for user in _reviewer_users(form.charity, form)]


# ── texts ──


def _form_title(application, locale: str) -> str:
    form = application.form
    if form is None:
        return application.form_title
    return pick(form.translations, locale, "title", form.title, form.language) or application.form_title


def _local_date(application, value, locale: str) -> str:
    if value is None:
        return ""
    day = local(application.charity, value).date()
    return day.strftime("%d/%m/%Y") if locale == "ar" else format_date(day, locale)


def _days_waiting(application) -> str:
    return str(max((timezone.now() - application.created_at).days, 0))


def application_values(application, locale: str) -> dict:
    return {
        "reference_code": application.reference_code,
        "form": _form_title(application, locale),
        "applied_on": _local_date(application, application.created_at, locale),
        "waiting_days": _days_waiting(application),
        "missing_documents": (application.missing_documents or "").strip(),
    }


def form_values(form, locale: str) -> dict:
    return {"form": pick(form.translations, locale, "title", form.title, form.language)}


def application_details(application, locale: str) -> list[tuple[str, str]]:
    lang = locale if locale in ("en", "tr", "ar") else "en"
    return [
        (DETAIL_LABELS["form"][lang], _form_title(application, locale)),
        (DETAIL_LABELS["code"][lang], application.reference_code),
        (DETAIL_LABELS["date"][lang], _local_date(application, application.created_at, locale)),
    ]


def sample_details(locale: str) -> list[tuple[str, str]]:
    lang = locale if locale in ("en", "tr", "ar") else "en"
    samples = {"tr": "Gönüllü başvuru formu", "en": "Volunteer application form", "ar": "استمارة طلب التطوع"}
    return [
        (DETAIL_LABELS["form"][lang], samples[lang]),
        (DETAIL_LABELS["code"][lang], "K7M2-Q9XA"),
        (DETAIL_LABELS["date"][lang], {"en": "19 Nov 2026", "tr": "19.11.2026", "ar": "19/11/2026"}[lang]),
    ]


# ── links (made at send time) ──


def application_links(application, recipient: Recipient, locale: str) -> dict:
    from apps.mailer.services import frontend_link

    if recipient.ref.startswith(staff.PREFIX):
        return {"application": frontend_link(f"forms/applications/{application.pk}")}
    return {"status": frontend_link("apply/status")}


def form_links(form, recipient: Recipient, locale: str) -> dict:
    from apps.mailer.services import frontend_link

    return {"form": frontend_link(f"forms/{form.pk}")}


# ── the send log ──


def form_titles(charity, ids) -> dict:
    rows = ApplicationForm.objects.filter(charity=charity, id__in=_uuids(ids)).values_list("id", "title")
    return {str(pk): title for pk, title in rows}


def application_codes(charity, ids) -> dict:
    """The log shows the reference code, never the applicant's name, as the record's title."""
    rows = ApplicationSubmission.objects.filter(charity=charity, id__in=_uuids(ids)).values_list("id", "reference_code")
    return {str(pk): code for pk, code in rows}


def applicant_names(charity, refs) -> dict:
    ids = [ref[len(APPLICANT_PREFIX) :] for ref in refs if ref.startswith(APPLICANT_PREFIX)]
    rows = ApplicationSubmission.objects.filter(charity=charity, id__in=_uuids(ids)).values_list("id", "applicant_name")
    return {f"{APPLICANT_PREFIX}{pk}": name for pk, name in rows}
