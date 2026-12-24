"""Volunteer age: nobody under 18 becomes a volunteer, and only a date staff checked makes someone an adult.

Every way a volunteer record is created or given a date of birth (staff form, public application form, spreadsheet
import, all through `api.volunteers.services`) refuses a date under `MINIMUM_VOLUNTEER_AGE` with
`error.volunteers.under_minimum_age`. The rule has no switch. The one exception is staff verifying a date
(`verify_date_of_birth`): it records the truth, and the age answer then says `minor` so staff can end the record (a
refusal would leave the person looking like an adult). Staff cannot approve or activate such a record.

A date that staff did not verify proves nothing: the age is `unverified`, never `adult`.
"""

from datetime import date

from django.utils import timezone

from .models import Volunteer

MINIMUM_VOLUNTEER_AGE = 18
UNDER_MINIMUM_AGE = "error.volunteers.under_minimum_age"

ADULT = "adult"
MINOR = "minor"
UNVERIFIED = "unverified"


class MinorsError(Exception):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def age_on(birth: date, day: date) -> int:
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def is_under_minimum_age(birth: date | str | None, today: date | None = None) -> bool:
    """A stated date of birth (verified or not) under the minimum volunteer age."""
    if not birth:
        return False
    if isinstance(birth, str):
        birth = date.fromisoformat(birth)
    return age_on(birth, today or timezone.localdate()) < MINIMUM_VOLUNTEER_AGE


def refuse_under_minimum_age(birth: date | None, today: date | None = None) -> None:
    """No date at all is no refusal: the age is unknown until staff verify it."""
    if is_under_minimum_age(birth, today):
        raise MinorsError(UNDER_MINIMUM_AGE)


def age_status(volunteer: Volunteer, today: date | None = None) -> str:
    if volunteer.dob_verified_at is None or volunteer.date_of_birth is None:
        return UNVERIFIED
    return MINOR if is_under_minimum_age(volunteer.date_of_birth, today) else ADULT


def verify_date_of_birth(volunteer: Volunteer, birth: date, staff_user) -> Volunteer:
    """Records the date staff checked against an ID, under 18 too. Callers check `volunteers.verify_dob`."""
    today = timezone.localdate()
    if birth > today or age_on(birth, today) > 120:
        raise MinorsError("error.volunteers.invalid_date_of_birth")
    volunteer.date_of_birth = birth
    # The date being verified is the one stored: `save` must not treat it as a change of a verified date.
    volunteer._stored_date_of_birth = birth
    volunteer.dob_verified_at = timezone.now()
    volunteer.dob_verified_by = staff_user
    volunteer.save(update_fields=["date_of_birth", "dob_verified_at", "dob_verified_by", "updated_at"])
    return volunteer


def clear_date_of_birth_verification(volunteer: Volunteer) -> Volunteer:
    volunteer.dob_verified_at = None
    volunteer.dob_verified_by = None
    volunteer.save(update_fields=["dob_verified_at", "dob_verified_by", "updated_at"])
    return volunteer
