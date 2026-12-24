"""Is this applicant already one of the charity's records?

Volunteers match by e-mail, then phone. Beneficiaries match by national ID, phone
(their own or their household's), household e-mail, then first + last name with
the same birth date. A match never creates a second record: the application is
attached to the existing one and flagged for staff (the applicant is not told).

A child with an orphan file is never a match: the "duplicate" mark and its reason would tell every reader of the
applications that the child is known. The application makes a record of its own, as for an unknown person, and the
child's file gets a task when the ID number is the same (`apps/orphans/duplicates.py`).
"""

from dataclasses import dataclass

from api.applications.security import normalize_phone
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans.shield import without_children
from apps.volunteers.models import Volunteer

# Turkish letters folded to ASCII so "Şükrü Işık" and "sukru isik" compare equal.
_FOLD = str.maketrans("çğıİöşüÇĞÖŞÜâîû", "cgiiosucgosuaiu")


def fold_name(value: str) -> str:
    return " ".join(str(value or "").translate(_FOLD).lower().split())


@dataclass(frozen=True)
class Match:
    record_id: object
    reason: str


def _phone_candidates(queryset, phone: str, field: str = "phone"):
    """Rows whose phone contains the last two digits (stored numbers are formatted freely, so only
    a short tail survives "0555 000 00 01"), then compared normalized."""
    digits = normalize_phone(phone)
    if not digits:
        return []
    rows = queryset.filter(**{f"{field}__contains": digits[-2:]}).values_list("id", field)
    return [row_id for row_id, value in rows if normalize_phone(value) == digits]


def find_volunteer(charity, email: str, phone: str) -> Match | None:
    if email:
        # Soft-deleted rows count too: the e-mail stays unique per charity in the database.
        found = (
            Volunteer.objects.filter(charity=charity, email__iexact=email)
            .order_by("is_deleted", "-created_at")
            .values_list("id", flat=True)
            .first()
        )
        if found:
            return Match(found, "email")
    matches = _phone_candidates(Volunteer.objects.filter(charity=charity, is_deleted=False), phone)
    return Match(matches[0], "phone") if matches else None


def _household_member(household_ids) -> object | None:
    if not household_ids:
        return None
    return (
        without_children(Beneficiary.objects.filter(household_id__in=household_ids))
        .order_by("-is_head", "created_at")
        .values_list("id", flat=True)
        .first()
    )


def find_beneficiary(charity, mapped: dict) -> Match | None:
    people = without_children(Beneficiary.objects.filter(charity=charity))
    households = BeneficiaryHousehold.objects.filter(charity=charity)

    national_id = "".join(str(mapped.get("national_id_number") or "").split()).upper()
    if national_id:
        found = people.filter(national_id_number__iexact=national_id).values_list("id", flat=True).first()
        if found:
            return Match(found, "national_id")

    phone = str(mapped.get("phone") or "")
    by_phone = _phone_candidates(people, phone) or [_household_member(_phone_candidates(households, phone))]
    if by_phone and by_phone[0]:
        return Match(by_phone[0], "phone")

    email = str(mapped.get("email") or "")
    if email:
        household_ids = list(households.filter(email__iexact=email).values_list("id", flat=True)[:5])
        member = _household_member(household_ids)
        if member:
            return Match(member, "email")

    birth = mapped.get("date_of_birth")
    first, last = fold_name(mapped.get("first_name")), fold_name(mapped.get("last_name"))
    if birth and first:
        for row_id, row_first, row_last in people.filter(date_of_birth=birth).values_list(
            "id", "first_name", "last_name"
        ):
            if fold_name(row_first) == first and fold_name(row_last) == last:
                return Match(row_id, "name_birth_date")
    return None
