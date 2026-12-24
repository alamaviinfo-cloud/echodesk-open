"""Request bodies of the orphan routes. Answers are plain dicts built in `serialize.py` (their shape depends on what
the caller may see)."""

from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from apps.orphans import choices as c


def _choice(enum, blank: bool = True):
    values = tuple(enum.values) + (("",) if blank else ())
    return Literal[values]  # type: ignore[valid-type]


ParentStatus = _choice(c.ParentStatus, blank=False)
LossCause = _choice(c.LossCause)
Evidence = _choice(c.Evidence)
Verification = _choice(c.Verification, blank=False)
LivesWith = _choice(c.LivesWith)
Work = _choice(c.Work)
LegalRep = _choice(c.LegalRepresentative)
LegalRepRequired = _choice(c.LegalRepresentative, blank=False)
SchoolType = _choice(c.SchoolType)
NotAttending = _choice(c.NotAttendingReason)
Attendance = _choice(c.Attendance)
Performance = _choice(c.Performance)
ExitRoute = _choice(c.ExitRoute)
Gender = Literal["male", "female", "other", ""]
ProgramStatus = _choice(c.ProgramStatus, blank=False)
GeneralHealth = _choice(c.GeneralHealth)
Vaccination = _choice(c.Vaccination)
OrphanClass = Literal[c.ALL_CLASSES]  # type: ignore[valid-type]

Short = Field(default=None, max_length=300)
ScoreCriterion = Literal["orphanhood", "financial", "family_size", "housing", "health_education"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChildIn(_Strict):
    first_name: str = Field(min_length=1, max_length=150)
    last_name: str = Field(default="", max_length=150)
    gender: Gender = ""
    date_of_birth: date | None = None


class ChildPatch(_Strict):
    """A correction of the child's record: only the sent fields change (a birth date alone, say)."""

    first_name: str | None = Field(default=None, min_length=1, max_length=150)
    last_name: str | None = Field(default=None, max_length=150)
    gender: Gender | None = None
    date_of_birth: date | None = None

    @field_validator("first_name", "last_name", "gender")
    @classmethod
    def _not_null(cls, value):
        # Sent as null these would empty a required name or a text field: leave them out instead.
        if value is None:
            raise ValueError("error.orphans.field_required")
        return value


class HouseholdIn(_Strict):
    head_name: str = Field(min_length=1, max_length=255)
    phone: str = Field(default="", max_length=50)
    community: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=120)
    city: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=2000)


class IdentityIn(_Strict):
    name_native: str | None = Field(default=None, max_length=200)
    birthplace: str | None = Field(default=None, max_length=200)
    nationality: str | None = Field(default=None, max_length=100)
    id_document_type: str | None = Field(default=None, max_length=40)
    id_number: str | None = Field(default=None, max_length=40)
    school_name: str | None = Field(default=None, max_length=200)


class HealthIn(_Strict):
    general_health: GeneralHealth | None = None
    chronic_illness: str | None = Short
    functioning: dict[str, str] | None = None
    height_cm: int | None = Field(default=None, ge=20, le=250)
    weight_kg: Decimal | None = Field(default=None, ge=1, le=300, max_digits=5, decimal_places=1)
    vaccination: Vaccination | None = None
    medication: str | None = Short
    last_checkup: date | None = None
    psychosocial_note: str | None = Field(default=None, max_length=5000)
    referrals: str | None = Field(default=None, max_length=5000)
    caregiver_health: str | None = Short

    @field_validator("functioning")
    @classmethod
    def _functioning(cls, value):
        if value is None:
            return value
        for domain, level in value.items():
            if domain not in c.FUNCTION_DOMAINS or level not in c.FUNCTION_LEVELS:
                raise ValueError("error.orphans.invalid_functioning")
        return value


class FileFields(_Strict):
    """Every editable field of the file itself (all optional: only the sent ones change)."""

    legacy_code: str | None = Field(default=None, max_length=64)
    birth_date_estimated: bool | None = None
    mother_tongue: str | None = Field(default=None, max_length=60)
    languages: list[str] | None = Field(default=None, max_length=10)

    father_name: str | None = Field(default=None, max_length=200)
    father_status: ParentStatus | None = None
    father_status_date: date | None = None
    father_status_year: int | None = Field(default=None, ge=1900, le=2100)
    father_cause: LossCause | None = None
    father_evidence: Evidence | None = None
    father_verification: Verification | None = None
    mother_name: str | None = Field(default=None, max_length=200)
    mother_status: ParentStatus | None = None
    mother_status_date: date | None = None
    mother_status_year: int | None = Field(default=None, ge=1900, le=2100)
    mother_cause: LossCause | None = None
    mother_evidence: Evidence | None = None
    mother_verification: Verification | None = None

    lives_with: LivesWith | None = None
    caregiver_name: str | None = Field(default=None, max_length=200)
    caregiver_relation: str | None = Field(default=None, max_length=80)
    caregiver_birth_year: int | None = Field(default=None, ge=1900, le=2100)
    caregiver_phone: str | None = Field(default=None, max_length=50)
    caregiver_work: Work | None = None
    legal_representative: LegalRep | None = None

    attends_school: bool | None = None
    not_attending_reason: NotAttending | None = None
    school_type: SchoolType | None = None
    grade: str | None = Field(default=None, max_length=30)
    attendance: Attendance | None = None
    performance: Performance | None = None
    extra_courses: str | None = Short
    school_costs: str | None = Short
    teacher_note: str | None = Field(default=None, max_length=5000)

    hobbies: str | None = Short
    favourite_subjects: str | None = Short
    dream: str | None = Short
    talents: str | None = Short
    own_words: str | None = Field(default=None, max_length=5000)

    intake_date: date | None = None
    responsible_worker_id: UUID | None = None
    next_visit_date: date | None = None
    planned_exit_date: date | None = None
    planned_exit_route: ExitRoute | None = None
    source_partner: str | None = Field(default=None, max_length=200)
    source_period: str | None = Field(default=None, max_length=100)

    @field_validator("languages")
    @classmethod
    def _languages(cls, value):
        if value is None:
            return value
        cleaned = [item.strip()[:60] for item in value if item and item.strip()]
        return list(dict.fromkeys(cleaned))


# The organization's own fields, {key: value} (checked against the definitions in `apps.orphans.custom_fields`;
# null or "" removes a value). `custom` = the file's fields, `household_custom` = the household's.
CustomValues = dict[str, Any] | None


class OrphanCreate(FileFields):
    # The child: an existing beneficiary, or a new one in the household.
    beneficiary_id: UUID | None = None
    child: ChildIn | None = None
    # The household: an existing one (required for a new child unless `household` is given), or a new one.
    household_id: UUID | None = None
    household: HouseholdIn | None = None
    identity: IdentityIn | None = None
    health: HealthIn | None = None
    custom: CustomValues = None
    household_custom: CustomValues = None
    # The user saw the duplicate candidates and still wants a new file.
    duplicates_confirmed: bool = False
    # One per "Kaydet" on the create screen (a fresh UUID per form, kept across retries): the same key again answers
    # the file the first request made.
    client_uuid: UUID | None = None


class OrphanUpdate(FileFields):
    child: ChildPatch | None = None
    identity: IdentityIn | None = None
    health: HealthIn | None = None
    custom: CustomValues = None
    household_custom: CustomValues = None
    # Put an accepted file on the waiting list, or take it off.
    on_waiting_list: bool | None = None
    # Why the care arrangement changed (kept in the care history).
    care_change_reason: str | None = Field(default=None, max_length=300)


class StatusIn(_Strict):
    status: ProgramStatus
    reason: str = Field(default="", max_length=32)
    note: str = Field(default="", max_length=500)


class DuplicateCheckIn(_Strict):
    household_id: UUID | None = None
    beneficiary_id: UUID | None = None
    first_name: str = Field(default="", max_length=150)
    last_name: str = Field(default="", max_length=150)
    date_of_birth: date | None = None
    id_number: str = Field(default="", max_length=40)


class SettingsIn(_Strict):
    accepted_classes: list[OrphanClass] | None = None
    intake_min_age: int | None = Field(default=None, ge=0, le=25)
    intake_max_age: int | None = Field(default=None, ge=0, le=25)
    exit_age: int | None = Field(default=None, ge=1, le=30)
    exit_at_school_year_end: bool | None = None
    school_year_end_month: int | None = Field(default=None, ge=1, le=12)
    school_year_end_day: int | None = Field(default=None, ge=1, le=31)
    fiqh_age_limit: int | None = Field(default=None, ge=1, le=30)
    clear_fiqh_age_limit: bool = False
    fiqh_note: str | None = Field(default=None, max_length=300)
    file_prefix: str | None = Field(default=None, max_length=6)
    visit_interval_months: int | None = Field(default=None, ge=1, le=24)
    # The priority score: a weight per criterion (0–100), the waiting points.
    score_weights: dict[ScoreCriterion, int] | None = None
    waiting_points_per_month: int | None = Field(default=None, ge=0, le=20)
    waiting_points_max: int | None = Field(default=None, ge=0, le=100)
    reassessment_interval_months: int | None = Field(default=None, ge=1, le=36)

    @field_validator("score_weights")
    @classmethod
    def _weights_in_range(cls, value):
        if value is not None and any(not 0 <= weight <= 100 for weight in value.values()):
            raise ValueError("error.orphans.invalid_weights")
        return value


class DocumentIn(_Strict):
    present: bool | None = None
    issued_on: date | None = None
    valid_until: date | None = None
    verified: bool | None = None
    note: str | None = Field(default=None, max_length=500)


class ConsentIn(_Strict):
    purpose: Literal[tuple(c.ConsentPurpose.values)]  # type: ignore[valid-type]
    given_by_type: LegalRepRequired
    given_by_name: str = Field(default="", max_length=200)
    child_assent: Literal[tuple(c.ChildAssent.values)] = "not_asked"  # type: ignore[valid-type]
    method: Literal[tuple(c.ConsentMethod.values)]  # type: ignore[valid-type]
    witness_name: str = Field(default="", max_length=200)
    language: str = Field(default="", max_length=20)
    text_version: str = Field(default="", max_length=40)
    given_on: date
    valid_until: date | None = None


class WithdrawIn(_Strict):
    reason: str = Field(default="", max_length=300)


class MediaUpdate(_Strict):
    captured_on: date | None = None
    consent_id: UUID | None = None
    expires_on: date | None = None
    approved: bool | None = None
    note: str | None = Field(default=None, max_length=300)


class StepUpIn(_Strict):
    password: str = Field(default="", max_length=256)
    code: str = Field(default="", max_length=16)


# ── workflow, visits, wellbeing, tasks, needs plan, protection ──


class SubmitIn(_Strict):
    note: str = Field(default="", max_length=1000)


class ProposalIn(_Strict):
    kind: Literal["suspend", "reinstate", "exit", "readmit"]
    reason: str = Field(default="", max_length=32)
    note: str = Field(default="", max_length=1000)


class ApproveIn(_Strict):
    # Only for a submitted file: the decider chooses accept (active) or reject (not_eligible).
    to_status: Literal["active", "not_eligible", ""] = ""
    reason: str = Field(default="", max_length=32)
    note: str = Field(default="", max_length=1000)
    # Accept: whether the file goes on the waiting list (left out: yes).
    join_waiting_list: bool | None = None


class DecisionNoteIn(_Strict):
    note: str = Field(max_length=1000)


class NoteIn(_Strict):
    note: str = Field(default="", max_length=500)


class VisitIn(_Strict):
    kind: Literal[tuple(c.VisitKind.values)]  # type: ignore[valid-type]
    outcome: Literal[tuple(c.VisitOutcome.values)] = "done"  # type: ignore[valid-type]
    not_possible_reason: _choice(c.VisitNotPossibleReason) = ""  # type: ignore[valid-type]
    visit_date: date
    assessment_id: UUID | None = None
    client_uuid: UUID | None = None
    child_seen: bool | None = None
    same_address: bool | None = None
    same_caregiver: bool | None = None
    school_attendance: _choice(c.VisitSchool) | None = None  # type: ignore[valid-type]
    health_status: _choice(c.VisitHealth) | None = None  # type: ignore[valid-type]
    support_received: _choice(c.SupportReceived) | None = None  # type: ignore[valid-type]
    new_needs: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=5000)
    latitude: Decimal | None = Field(default=None, max_digits=9, decimal_places=6)
    longitude: Decimal | None = Field(default=None, max_digits=9, decimal_places=6)
    gps_accuracy: float | None = Field(default=None, ge=0, le=100000)


class WellbeingIn(_Strict):
    assessed_on: date
    visit_id: UUID | None = None
    client_uuid: UUID | None = None
    nutrition: int = Field(ge=1, le=4)
    shelter_care: int = Field(ge=1, le=4)
    protection: int = Field(ge=1, le=4)
    health: int = Field(ge=1, le=4)
    psychosocial: int = Field(ge=1, le=4)
    education: int = Field(ge=1, le=4)
    note: str = Field(default="", max_length=1000)


class TaskCloseIn(_Strict):
    status: Literal["done", "cancelled"] = "done"
    note: str = Field(max_length=1000)


class GoalIn(_Strict):
    area: Literal[tuple(c.GoalArea.values)]  # type: ignore[valid-type]
    goal: str = Field(min_length=1, max_length=500)
    for_child: bool = True
    responsible_id: UUID | None = None
    due_on: date | None = None
    status: Literal[tuple(c.GoalStatus.values)] = "planned"  # type: ignore[valid-type]
    referral_note: str = Field(default="", max_length=300)
    outcome: str = Field(default="", max_length=1000)
    next_review_on: date | None = None


class GoalUpdate(_Strict):
    area: Literal[tuple(c.GoalArea.values)] | None = None  # type: ignore[valid-type]
    goal: str | None = Field(default=None, min_length=1, max_length=500)
    responsible_id: UUID | None = None
    due_on: date | None = None
    status: Literal[tuple(c.GoalStatus.values)] | None = None  # type: ignore[valid-type]
    referral_note: str | None = Field(default=None, max_length=300)
    outcome: str | None = Field(default=None, max_length=1000)
    next_review_on: date | None = None
    reviewed: bool = False


class ConcernIn(_Strict):
    household_id: UUID
    orphan_id: UUID | None = None
    concern_type: Literal[tuple(c.ConcernType.values)]  # type: ignore[valid-type]
    risk_level: Literal[tuple(c.RiskLevel.values)]  # type: ignore[valid-type]
    observed: str = Field(default="", max_length=10000)
    actions_taken: str = Field(default="", max_length=10000)
    next_follow_up_on: date | None = None


class ConcernUpdate(_Strict):
    orphan_id: UUID | None = None
    concern_type: Literal[tuple(c.ConcernType.values)] | None = None  # type: ignore[valid-type]
    risk_level: Literal[tuple(c.RiskLevel.values)] | None = None  # type: ignore[valid-type]
    observed: str | None = Field(default=None, max_length=10000)
    actions_taken: str | None = Field(default=None, max_length=10000)
    next_follow_up_on: date | None = None
    open: bool = False


class FollowUpIn(_Strict):
    happened_on: date
    note: str = Field(default="", max_length=10000)
    next_follow_up_on: date | None = None


class CloseConcernIn(_Strict):
    reported_to_ministry: bool | None = None
    ministry_report_reason: str = Field(default="", max_length=1000)
    reported_on: date | None = None
    closing_note: str = Field(default="", max_length=1000)


CustomFieldType = Literal["text", "long_text", "number", "date", "select", "multi_select", "yes_no"]


class CustomFieldIn(BaseModel):
    """A new orphan field of the organization."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=120)
    key: str | None = Field(default=None, max_length=40)
    target: Literal["file", "household"] = "file"
    field_type: CustomFieldType = "text"
    options: list[str] | None = Field(default=None, max_length=100)
    required: bool = False
    sensitive: bool = False
    sort_order: int | None = Field(default=None, ge=0, le=999)
    section: str | None = Field(default=None, max_length=60)
    help_text: str | None = Field(default=None, max_length=300)


class CustomFieldPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, max_length=120)
    field_type: CustomFieldType | None = None
    options: list[str] | None = Field(default=None, max_length=100)
    required: bool | None = None
    sensitive: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=999)
    section: str | None = Field(default=None, max_length=60)
    help_text: str | None = Field(default=None, max_length=300)
    retired: bool | None = None


class CustomFieldOrderIn(BaseModel):
    ids: list[UUID] = Field(max_length=100)
