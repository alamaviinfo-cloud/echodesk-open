"""Orphan files as the API answers them (`orphans.program`). Identity and health are never here: they open through their
own routes (`identity_out`, `health_out`), each read in the access log.
"""

from dataclasses import dataclass, field
from datetime import date

from apps.orphans import checklist, classify
from apps.orphans import choices as c
from apps.orphans.models import OrphanFile, OrphanSettings

CARE_FIELDS = (
    "lives_with",
    "caregiver_name",
    "caregiver_relation",
    "caregiver_birth_year",
    "caregiver_phone",
    "caregiver_work",
    "legal_representative",
)
PARENT_FIELDS = tuple(
    f"{parent}_{part}"
    for parent in ("father", "mother")
    for part in ("name", "status", "status_date", "status_year", "cause", "evidence", "verification")
)
# Who supplied the list the file came from, and for which period ("2026 Q3").
SOURCE_FIELDS = ("source_partner", "source_period")
EDUCATION_FIELDS = (
    "attends_school",
    "not_attending_reason",
    "school_type",
    "grade",
    "attendance",
    "performance",
    "extra_courses",
    "school_costs",
    "teacher_note",
)
PERSONAL_FIELDS = ("hobbies", "favourite_subjects", "dream", "talents", "own_words")
PROGRAM_FIELDS = (
    "status",
    "status_reason",
    "status_note",
    "status_changed_at",
    "intake_date",
    "next_visit_date",
    "planned_exit_date",
    "planned_exit_route",
)
FILE_FIELDS = (
    "legacy_code",
    "birth_date_estimated",
    "mother_tongue",
    "languages",
    *PARENT_FIELDS,
    *CARE_FIELDS,
    *EDUCATION_FIELDS,
    *PERSONAL_FIELDS,
    *PROGRAM_FIELDS,
    "waiting_since",
    *SOURCE_FIELDS,
)
IDENTITY_FIELDS = ("name_native", "birthplace", "nationality", "id_document_type", "id_number", "school_name")
HEALTH_FIELDS = (
    "general_health",
    "chronic_illness",
    "functioning",
    "height_cm",
    "weight_kg",
    "vaccination",
    "medication",
    "last_checkup",
    "psychosocial_note",
    "referrals",
    "caregiver_health",
)


@dataclass
class View:
    """What one answer needs besides the rows: today, the settings, the caller's access."""

    today: date
    settings: OrphanSettings
    access: object
    # {child id: birth year} of the children whose date of birth is missing (`files.know_ages`).
    birth_years: dict = field(default_factory=dict)

    def age(self, child) -> dict:
        """A child's age for reading: by the date of birth, else about right from the year their household's roster
        gives. The rules (intake range, exit, assent) never use an estimated age."""
        if child.date_of_birth:
            return {"age": classify.age_on(child.date_of_birth, self.today), "age_estimated": False}
        year = self.birth_years.get(child.id)
        return {"age": max(self.today.year - year, 0) if year else None, "age_estimated": year is not None}


def waiting_days(orphan: OrphanFile, today: date) -> int | None:
    if not orphan.waiting_since:
        return None
    return max((today - orphan.waiting_since).days, 0)


def _person(user) -> dict | None:
    return {"id": user.id, "name": user.full_name} if user is not None else None


def row_full(orphan: OrphanFile, view: View, *, problems: int | None = None) -> dict:
    child, household = orphan.child, orphan.household
    return {
        "id": orphan.id,
        "file_number": orphan.file_number,
        "legacy_code": orphan.legacy_code,
        "child_id": child.id,
        "household_id": household.id,
        "household_code": household.code,
        "first_name": child.first_name,
        "last_name": child.last_name,
        "full_name": child.full_name,
        "gender": child.gender,
        "birth_date": child.date_of_birth,
        "birth_date_estimated": orphan.birth_date_estimated,
        **view.age(child),
        "community": household.community,
        "country": household.country,
        "city": household.city,
        "source_partner": orphan.source_partner,
        "source_period": orphan.source_period,
        "orphan_class": orphan.orphan_class,
        # Every programme group the child is in (the class above is one of them); accepted when any of them is.
        "classes": list(classify.matching_classes(orphan.father_status, orphan.mother_status)),
        "class_accepted": classify.class_accepted(orphan.father_status, orphan.mother_status, view.settings),
        "status": orphan.status,
        "on_waiting_list": orphan.waiting_since is not None,
        "waiting_days": waiting_days(orphan, view.today),
        "responsible_worker": _person(orphan.responsible_worker),
        "next_visit_date": orphan.next_visit_date,
        "attends_school": orphan.attends_school,
        "open_items": problems,
    }


def detail_full(orphan: OrphanFile, view: View, *, siblings: list[dict], problems: dict) -> dict:
    access = view.access
    data = row_full(orphan, view, problems=len(problems["documents"]) + len(problems["consents"]))
    data.update({name: getattr(orphan, name) for name in FILE_FIELDS})
    data.update(
        {
            "fiqh_orphan": classify.fiqh_orphan(
                orphan.father_status, orphan.child.date_of_birth, view.settings, view.today
            ),
            "fiqh_note": view.settings.fiqh_note if view.settings.fiqh_age_limit is not None else "",
            "father_missing_months": _missing_months(
                orphan.father_status, orphan.father_status_date, orphan.father_status_year, view.today
            ),
            "mother_missing_months": _missing_months(
                orphan.mother_status, orphan.mother_status_date, orphan.mother_status_year, view.today
            ),
            "household_district": orphan.household.district,
            "household_address": orphan.household.address,
            "household_family_size": orphan.household.family_size,
            "child_notes": orphan.child.notes,
            "siblings": siblings,
            "open_documents": problems["documents"],
            "open_consents": problems["consents"],
            "created_at": orphan.created_at,
            "updated_at": orphan.updated_at,
            # Opened apart, never in this answer.
            "identity_hidden": True,
            "health_hidden": True,
            "can": {
                "edit": access.may_edit(orphan),
                "identity": access.sees_identity,
                "health": access.sees_health,
                "decide": access.has("decide"),
                "settings": access.has("settings"),
            },
        }
    )
    return data


def _missing_months(status: str, since: date | None, year: int | None, today: date) -> int | None:
    if status not in (c.ParentStatus.MISSING, c.ParentStatus.DETAINED):
        return None
    if since is None and year:
        # Only the year is known: counted from its last day, so the months are never more than certain.
        since = date(year, 12, 31)
    return classify.months_since(since, today)


def identity_out(orphan: OrphanFile) -> dict:
    identity = getattr(orphan, "identity", None)
    values = {name: getattr(identity, name) if identity else "" for name in IDENTITY_FIELDS}
    # The child's beneficiary record may carry its own number (typed in the beneficiaries module).
    values["beneficiary_national_id"] = orphan.child.national_id_number
    values["beneficiary_document_type"] = orphan.child.document_type
    # The organization's sensitive fields open with the identity fields (same permission, same log).
    from apps.orphans import custom_fields

    sensitive = custom_fields.values_out(orphan, sensitive=True)
    values["custom"], values["household_custom"] = sensitive["file"], sensitive["household"]
    return values


def health_out(orphan: OrphanFile) -> dict:
    health = getattr(orphan, "health", None)
    out = {}
    for name in HEALTH_FIELDS:
        value = getattr(health, name) if health else None
        if name == "functioning":
            value = value or {}
        elif value is None and name not in ("height_cm", "weight_kg", "last_checkup"):
            value = ""
        out[name] = value
    return out


def sibling_out(sibling: OrphanFile, view: View) -> dict:
    return {
        "id": sibling.id,
        "file_number": sibling.file_number,
        "full_name": sibling.child.full_name,
        **view.age(sibling.child),
        "status": sibling.status,
    }


def document_out(row, doc_type: str, required: bool, view: View) -> dict:
    problem = checklist.document_problem(row, view.today)
    return {
        "doc_type": doc_type,
        "required": required,
        "present": bool(row and row.present),
        "issued_on": row.issued_on if row else None,
        "valid_until": row.valid_until if row else None,
        "problem": problem if (required or problem != "missing") else "",
        "verified": bool(row and row.verified_at),
        "verified_by": _person(row.verified_by) if row and row.verified_by_id else None,
        "verified_at": row.verified_at if row else None,
        "has_file": bool(row and row.file),
        "note": row.note if row else "",
        "updated_at": row.updated_at if row else None,
    }


def consent_out(consent, view: View) -> dict:
    return {
        "id": consent.id,
        "purpose": consent.purpose,
        "given_by_type": consent.given_by_type,
        "given_by_name": consent.given_by_name,
        "child_assent": consent.child_assent,
        "child_age_band": consent.child_age_band,
        "method": consent.method,
        "witness_name": consent.witness_name,
        "language": consent.language,
        "text_version": consent.text_version,
        "given_on": consent.given_on,
        "valid_until": consent.valid_until,
        "withdrawn_at": consent.withdrawn_at,
        "withdrawal_reason": consent.withdrawal_reason,
        "in_force": checklist.consent_in_force(consent, view.today, consent.orphan.child.date_of_birth),
        "reask": checklist.needs_reask(consent, view.today, consent.orphan.child.date_of_birth),
        "assent_warning": checklist.assent_warning(consent, consent.orphan.birth_date_estimated),
        "recorded_by": _person(consent.recorded_by) if consent.recorded_by_id else None,
        "created_at": consent.created_at,
    }
