"""Which documents and consents a file still needs ("tamamlanacaklar").

A document is required by what the file says: the birth certificate (or ID) and the caregiver's ID always, the
death certificate when a parent died, the guardianship document under a court-appointed guardian, the student
certificate and the report card while the child goes to school. It is missing when not present, expired after
`valid_until`, expiring within `EXPIRING_DAYS`. Consents: registration always; image use once there is a
image other than the ID photo.
"""

from datetime import date, timedelta

from . import choices as c
from . import classify

EXPIRING_DAYS = 30


def required_documents(orphan) -> set[str]:
    D = c.DocumentType
    required = {D.BIRTH_CERTIFICATE, D.CAREGIVER_ID}
    if c.ParentStatus.DECEASED in (orphan.father_status, orphan.mother_status):
        required.add(D.DEATH_CERTIFICATE)
    if orphan.legal_representative == c.LegalRepresentative.COURT_GUARDIAN:
        required.add(D.GUARDIANSHIP)
    if orphan.attends_school:
        required |= {D.STUDENT_CERTIFICATE, D.REPORT_CARD}
    return {str(d) for d in required}


def document_problem(row, today: date) -> str:
    """ "" when fine; else missing / expired / expiring."""
    if row is None or not row.present:
        return "missing"
    if row.valid_until and row.valid_until < today:
        return "expired"
    if row.valid_until and row.valid_until <= today + timedelta(days=EXPIRING_DAYS):
        return "expiring"
    return ""


def document_problems(orphan, rows: list, today: date) -> list[dict]:
    """Required documents that are missing or expired, and any present document about to expire."""
    by_type = {row.doc_type: row for row in rows}
    out = []
    required = required_documents(orphan)
    for doc_type in c.DocumentType.values:
        row = by_type.get(doc_type)
        problem = document_problem(row, today)
        if not problem or (doc_type not in required and problem == "missing"):
            continue
        out.append({"doc_type": doc_type, "problem": problem, "valid_until": row.valid_until if row else None})
    return out


def consent_in_force(consent, today: date, birth: date | None = None) -> bool:
    """Not withdrawn, not expired, and the child's own say holds: a child who refused keeps it from holding at any
    age (also when the age is unknown), and from 12 the child's assent must have been given.

    "From 12" is the child's age TODAY (`birth`), not only the band recorded with the consent: a consent taken at 9
    without the child's written assent stops holding on the 12th birthday until it is asked again (`needs_reask`)."""
    if consent.withdrawn_at is not None:
        return False
    if consent.valid_until and consent.valid_until < today:
        return False
    if consent.child_assent == c.ChildAssent.REFUSED:
        return False
    if consent.child_assent != c.ChildAssent.GIVEN and c.ASSENT_REQUIRED_FROM in (
        consent.child_age_band,
        classify.assent_band(birth, today),
    ):
        return False
    return True


def needs_reask(consent, today: date, birth: date | None) -> bool:
    """The child turned 12 since a consent recorded without the child's assent: ask again (in the child's words)."""
    if consent.withdrawn_at is not None or (consent.valid_until and consent.valid_until < today):
        return False
    if consent.child_assent in (c.ChildAssent.GIVEN, c.ChildAssent.REFUSED):
        return False
    return (
        consent.child_age_band != c.ASSENT_REQUIRED_FROM
        and classify.assent_band(birth, today) == c.ASSENT_REQUIRED_FROM
    )


def assent_warning(consent, birth_date_estimated: bool) -> str:
    """Why the age band behind a consent may be wrong: "age_unknown" (no birth date when it was recorded), "age_estimated"
    (an estimated birth date), or ""."""
    if not consent.child_age_band:
        return "age_unknown"
    return "age_estimated" if birth_date_estimated else ""


def needed_consents(*, has_images: bool) -> set[str]:
    needed = {c.ConsentPurpose.REGISTRATION.value}
    if has_images:
        needed.add(c.ConsentPurpose.IMAGE_USE.value)
    return needed


def missing_consents(orphan, consents: list, today: date, *, has_images: bool) -> list[str]:
    birth = orphan.child.date_of_birth
    held = {consent.purpose for consent in consents if consent_in_force(consent, today, birth)}
    return sorted(needed_consents(has_images=has_images) - held)
