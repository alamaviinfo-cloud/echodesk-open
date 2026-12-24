"""Applications as staff read them, with sensitive values left out.

Sensitive answers (standard fields that are sensitive on the record, custom
questions marked sensitive, documents of beneficiary applications) are only shown
to people holding the kind's `*.view_sensitive`; everyone else gets `hidden`.
"""

from api.applications.access import KindAccess
from api.files.services import file_download_url
from apps.applications import catalog
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.files.models import CharityFile
from apps.orphans import shield
from apps.volunteers.sensitive import shown_status


def submission_qs(charity):
    return ApplicationSubmission.objects.filter(charity=charity).select_related(
        "volunteer", "beneficiary", "beneficiary__orphan_file", "household", "reviewed_by"
    )


def _record(s: ApplicationSubmission, access: KindAccess) -> dict | None:
    if s.volunteer_id and s.volunteer:
        v = s.volunteer
        return {
            "type": "volunteer",
            "id": v.id,
            "code": v.code,
            "name": v.full_name,
            "status": shown_status(v.status, access.can("volunteer", "view_risk")),
            "available": not v.is_deleted,
        }
    if s.beneficiary_id and s.beneficiary:
        b = s.beneficiary
        if shield.hides(b):
            # A child with an orphan file: no linked record outside the orphan module (apps/orphans/shield.py).
            return None
        return {
            "type": "beneficiary",
            "id": b.id,
            "code": b.code,
            "name": b.full_name,
            "status": b.status,
            "household_id": s.household_id,
            "available": True,
        }
    return None


def _answer(s: ApplicationSubmission, key: str) -> dict | None:
    """The answer filling a standard field."""
    return next((a for a in s.answers or [] if a.get("maps_to") == key), None)


def _record_value(s: ApplicationSubmission, key: str) -> str:
    """A contact value that lives on the record instead of the application."""
    if key == "phone":
        # Not the phone of a child who got an orphan file since (apps/orphans/shield.py).
        person = None if shield.hides(s.beneficiary) else s.beneficiary
        return (person.phone if person else "") or (s.household.phone if s.household_id and s.household else "")
    if key == "email":
        return s.household.email if s.household_id and s.household else ""
    return ""


def sees_birth_dates(access: KindAccess, kind: str) -> bool:
    """A volunteer applicant's birth date is shown as on the volunteer record (`apps.volunteers.sensitive`): with
    `volunteers.view_sensitive` or `volunteers.verify_dob` only (it decides the 18-and-over rule)."""
    if kind != "volunteer":
        return True
    return access.can(kind, "view_sensitive") or access.can(kind, "verify_dob")


def contact_of(s: ApplicationSubmission, access: KindAccess) -> tuple[str, str, bool]:
    return _contact(s, access.can(s.kind, "view_sensitive"))


def _contact(s: ApplicationSubmission, sees_sensitive: bool) -> tuple[str, str, bool]:
    values, hidden = {}, False
    for key in ("email", "phone"):
        answer = _answer(s, key)
        if answer is None:
            values[key] = ""
            continue
        if answer.get("sensitive") and not sees_sensitive:
            values[key], hidden = "", True
            continue
        values[key] = _record_value(s, key) if answer.get("on_record") else str(answer.get("value") or "")
    return values["email"], values["phone"], hidden


def row(s: ApplicationSubmission, access: KindAccess) -> dict:
    email, phone, hidden = _contact(s, access.can(s.kind, "view_sensitive"))
    return {
        "id": s.id,
        "kind": s.kind,
        "form_id": s.form_id,
        "form_title": s.form_title,
        "reference_code": s.reference_code,
        "applicant_name": s.applicant_name,
        "contact_email": email,
        "contact_phone": phone,
        "contact_hidden": hidden,
        "status": s.status,
        "created_record": s.created_record,
        "duplicate_reason": s.duplicate_reason,
        "record": _record(s, access),
        "file_count": len(s.files or []),
        "language": s.language,
        "documents_requested": bool((s.missing_documents or "").strip()),
        "created_at": s.created_at,
        "reviewed_at": s.reviewed_at,
    }


def _on_record_value(s: ApplicationSubmission, key: str):
    """The current value of a standard field kept only on the record (read there, never copied)."""
    standard = catalog.standard_field(s.kind, key)
    if standard is None:
        return None
    child_hidden = shield.hides(s.beneficiary if s.beneficiary_id else None)
    holders = {
        catalog.ON_VOLUNTEER: s.volunteer if s.volunteer_id else None,
        catalog.ON_BENEFICIARY: s.beneficiary if s.beneficiary_id and not child_hidden else None,
        catalog.ON_BENEFICIARY_AND_HOUSEHOLD: s.beneficiary if s.beneficiary_id and not child_hidden else None,
        catalog.ON_HOUSEHOLD: s.household if s.household_id else None,
    }
    holder = holders.get(standard.target)
    value = getattr(holder, standard.model_field, None) if holder is not None else None
    return value if value not in ("", None, []) else None


def _answers(s: ApplicationSubmission, sees_sensitive: bool, sees_birth_date: bool = True) -> list[dict]:
    out = []
    for answer in s.answers or []:
        hidden = (bool(answer.get("sensitive")) and not sees_sensitive) or (
            answer.get("maps_to") == "date_of_birth" and not sees_birth_date
        )
        value = answer.get("value")
        if answer.get("on_record") and not hidden:
            value = _on_record_value(s, answer.get("maps_to", ""))
        out.append({**answer, "value": None if hidden else value, "hidden": hidden})
    return out


def _files(s: ApplicationSubmission, sees_sensitive: bool) -> list[dict]:
    ids = [meta["file_id"] for meta in s.files or [] if meta.get("file_id")]
    stored = {str(f.id): f for f in CharityFile.objects.filter(id__in=ids, charity_id=s.charity_id, is_deleted=False)}
    out = []
    for meta in s.files or []:
        hidden = bool(meta.get("sensitive")) and not sees_sensitive
        charity_file = stored.get(str(meta.get("file_id")))
        out.append(
            {
                "field_id": meta.get("field_id", ""),
                "label": meta.get("label", ""),
                "file_id": charity_file.id if charity_file else None,
                "name": "" if hidden else meta.get("name", ""),
                "size": meta.get("size"),
                "mime_type": meta.get("mime_type", ""),
                "download_url": file_download_url(charity_file) if charity_file and not hidden else "",
                "hidden": hidden,
            }
        )
    return out


def detail_answers(s: ApplicationSubmission, access: KindAccess) -> list[dict]:
    return _answers(s, access.can(s.kind, "view_sensitive"), sees_birth_dates(access, s.kind))


def detail(s: ApplicationSubmission, access: KindAccess) -> dict:
    sees_sensitive = access.can(s.kind, "view_sensitive")
    return {
        **row(s, access),
        "answers": detail_answers(s, access),
        "missing_documents": s.missing_documents,
        "missing_documents_at": s.missing_documents_at,
        "files": _files(s, sees_sensitive),
        # On an aid application it is also the person's leaving reason, which is hidden the same way.
        "review_note": s.review_note if sees_sensitive or s.kind != ApplicationForm.Kind.BENEFICIARY else "",
        "reviewed_by_name": s.reviewed_by.full_name if s.reviewed_by_id and s.reviewed_by else "",
        "consent_at": s.consent_at,
        "consent_text": s.consent_text,
    }
