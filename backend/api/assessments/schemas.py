"""Request bodies of the assessment API. Choice fields are plain strings checked against
`apps/assessments/choices.py` (one error code per field: `error.assessments.invalid_choice`)."""

import re
from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from apps.assessments import choices

PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}$")
MAX_MEMBERS = 40
# A drawn signature (PNG/JPEG/WebP as base64) stays small; the upload pipeline re-encodes it.
MAX_SIGNATURE_CHARS = 400_000


def _check_choice(field: str, value, allowed) -> None:
    if value in (None, ""):
        return
    if value not in allowed:
        raise ValueError(f"error.assessments.invalid_choice:{field}")


def _check_multi(field: str, values, allowed) -> list:
    values = list(dict.fromkeys(values or []))
    for value in values:
        if value not in allowed:
            raise ValueError(f"error.assessments.invalid_choice:{field}")
    return values


class RoundIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code_prefix: str = Field(min_length=2, max_length=10)
    country: str = Field("", max_length=120)
    region: str = Field("", max_length=120)
    starts_on: date | None = None
    ends_on: date | None = None
    status: str = "active"
    description: str = Field("", max_length=4000)
    targets: dict[str, int] = Field(default_factory=dict)

    @field_validator("code_prefix")
    @classmethod
    def _prefix(cls, value: str) -> str:
        value = value.strip().upper()
        if not PREFIX_RE.match(value):
            raise ValueError("error.assessments.invalid_prefix")
        return value

    @model_validator(mode="after")
    def _rest(self):
        _check_choice("status", self.status, choices.ROUND_STATUSES)
        from api.assessments.needs import FILTER_KEYS

        for key, number in self.targets.items():
            if key not in FILTER_KEYS or number < 0 or number > 1_000_000:
                raise ValueError("error.assessments.invalid_target")
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("error.assessments.invalid_dates")
        return self


class RoundUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    country: str | None = Field(None, max_length=120)
    region: str | None = Field(None, max_length=120)
    starts_on: date | None = None
    ends_on: date | None = None
    status: str | None = None
    description: str | None = Field(None, max_length=4000)
    targets: dict[str, int] | None = None

    @model_validator(mode="after")
    def _rest(self):
        _check_choice("status", self.status, choices.ROUND_STATUSES)
        if self.targets is not None:
            from api.assessments.needs import FILTER_KEYS

            for key, number in self.targets.items():
                if key not in FILTER_KEYS or number < 0 or number > 1_000_000:
                    raise ValueError("error.assessments.invalid_target")
        return self


class NewHousehold(BaseModel):
    """A household that is not in the registry yet (made together with its first assessment)."""

    head_name: str = Field(min_length=1, max_length=255)
    phone: str = Field("", max_length=50)
    address: str = Field("", max_length=2000)
    community: str = Field("", max_length=100)
    district: str = Field("", max_length=120)
    city: str = Field("", max_length=120)
    country: str = Field("", max_length=120)


class MemberIn(BaseModel):
    # Set when the person picked an existing member of the household; `create_new` when they confirmed a new one.
    beneficiary_id: UUID | None = None
    create_new: bool = False
    # The row of the version this one is based on (`based_on_id`) that this row was filled from, for a row whose person
    # the saver was not told (`roster.py`).
    previous_member_id: UUID | None = None
    given_name: str = Field(min_length=1, max_length=150)
    family_name: str = Field("", max_length=150)
    birth_year: int | None = Field(None, ge=1900, le=2100)
    gender: str = ""
    relation: str = ""
    school_work: str = ""
    needs: list[str] = Field(default_factory=list)
    vocational_field: str = Field("", max_length=200)

    @model_validator(mode="after")
    def _choices(self):
        self.given_name = self.given_name.strip()
        self.family_name = self.family_name.strip()
        if not self.given_name:
            raise ValueError("error.assessments.member_name_required")
        for name, allowed in choices.MEMBER_CHOICES.items():
            _check_choice(name, getattr(self, name), allowed)
        self.needs = _check_multi("needs", self.needs, choices.EMPOWERMENT_NEEDS)
        if self.birth_year and self.birth_year > date.today().year:
            raise ValueError("error.assessments.invalid_birth_year")
        return self


class AssessmentData(BaseModel):
    """The assessment's own fields. Everything is optional: a visit may stop early."""

    visit_date: date | None = None
    country: str = Field("", max_length=120)
    city: str = Field("", max_length=120)
    region: str = Field("", max_length=120)
    collector_name: str = Field("", max_length=200)
    interview_place: str = ""
    interview_place_other: str = Field("", max_length=200)
    consent_given: bool = False
    consent_by: str = ""
    consent_language: str = ""
    consent_text_version: str = Field("", max_length=40)
    latitude: Decimal | None = Field(None, ge=-90, le=90, max_digits=9, decimal_places=6)
    longitude: Decimal | None = Field(None, ge=-180, le=180, max_digits=9, decimal_places=6)
    gps_accuracy: float | None = Field(None, ge=0, le=100_000)

    head_full_name: str = Field("", max_length=255)
    head_gender: str = ""
    head_birth_year: int | None = Field(None, ge=1900, le=2100)
    head_marital_status: str = ""
    head_relation_to_children: str = ""

    mother_education: str = ""
    father_education: str = ""
    literacy: str = ""
    languages: list[str] = Field(default_factory=list)

    total_members: int | None = Field(None, ge=0, le=99)
    adults: int | None = Field(None, ge=0, le=99)
    children_under_18: int | None = Field(None, ge=0, le=99)
    elderly_over_60: int | None = Field(None, ge=0, le=99)
    pregnant_or_lactating: int | None = Field(None, ge=0, le=99)
    members_with_disability: int | None = Field(None, ge=0, le=99)
    school_age_out_of_school: int | None = Field(None, ge=0, le=99)

    origin_country: str = Field("", max_length=120)
    origin_region: str = Field("", max_length=120)
    left_origin_on: date | None = None
    arrived_on: date | None = None

    legal_status: str = ""
    document_type: str = ""
    document_number: str = Field("", max_length=60)

    has_support_nearby: str = ""
    support_from: list[str] = Field(default_factory=list)
    support_note: str = Field("", max_length=500)

    income_sources: list[str] = Field(default_factory=list)
    working_members: int | None = Field(None, ge=0, le=99)
    monthly_income_band: str = ""
    has_debt: str = ""

    other_aid: list[str] = Field(default_factory=list)
    other_aid_note: str = Field("", max_length=4000)

    housing_type: str = ""
    monthly_rent: Decimal | None = Field(None, ge=0, le=10_000_000, max_digits=12, decimal_places=2)
    rooms: int | None = Field(None, ge=0, le=99)
    heating: str = ""
    housing_problems: list[str] = Field(default_factory=list)

    meal_skipping: str = ""
    food_access: str = ""

    chronic_illness: str = ""
    healthcare_access: str = ""
    regular_medication: str = ""
    wg_seeing: str = ""
    wg_hearing: str = ""
    wg_walking: str = ""
    wg_remembering: str = ""
    wg_self_care: str = ""
    wg_communicating: str = ""

    observation: str = Field("", max_length=8000)
    interventions: list[str] = Field(default_factory=list)
    mother_needs: list[str] = Field(default_factory=list)
    mother_vocational_field: str = Field("", max_length=200)
    father_needs: list[str] = Field(default_factory=list)
    father_vocational_field: str = Field("", max_length=200)
    protection_concern: bool = False

    @model_validator(mode="after")
    def _choices(self):
        for name, allowed in choices.SINGLE_CHOICES.items():
            _check_choice(name, getattr(self, name), allowed)
        for name, allowed in choices.MULTI_CHOICES.items():
            setattr(self, name, _check_multi(name, getattr(self, name), allowed))
        this_year = date.today().year
        if self.head_birth_year and self.head_birth_year > this_year:
            raise ValueError("error.assessments.invalid_birth_year")
        if self.left_origin_on and self.arrived_on and self.arrived_on < self.left_origin_on:
            raise ValueError("error.assessments.invalid_dates")
        if self.legal_status in ("", "prefer_not_to_say"):
            # Not shared: no document either.
            self.document_type, self.document_number = "", ""
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("error.assessments.invalid_location")
        return self


class AssessmentIn(AssessmentData):
    round_id: UUID
    household_id: UUID | None = None
    household: NewHousehold | None = None
    # The version this one replaces (office edits must name the newest one: 409 otherwise).
    based_on_id: UUID | None = None
    members: list[MemberIn] = Field(default_factory=list, max_length=MAX_MEMBERS)
    # A signature drawn on the screen, as a data URL or bare base64.
    consent_signature_data: str | None = Field(None, max_length=MAX_SIGNATURE_CHARS)
    legacy_code: str = Field("", max_length=100)

    @model_validator(mode="after")
    def _household(self):
        if (self.household_id is None) == (self.household is None):
            raise ValueError("error.assessments.household_required")
        return self


class SyncItem(AssessmentIn):
    client_uuid: UUID
    submitted_at: str | None = Field(None, max_length=40)


class SyncIn(BaseModel):
    items: list[dict] = Field(min_length=1, max_length=20)


class DeviceIn(BaseModel):
    shared: bool


class ResolveMemberIn(BaseModel):
    action: str
    beneficiary_id: UUID | None = None

    @model_validator(mode="after")
    def _action(self):
        if self.action not in ("link", "create"):
            raise ValueError("error.assessments.invalid_action")
        if self.action == "link" and self.beneficiary_id is None:
            raise ValueError("error.assessments.beneficiary_required")
        return self


class RevealIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
