"""Pydantic schemas for volunteer endpoints."""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from api.common_schemas import UpdateIn

VolunteerStatus = Literal[
    "applied",
    "under_review",
    "approved",
    "active",
    "inactive",
    "rejected",
    "risk",
    "leaved",
]

VolunteerType = Literal[
    "continuous",
    "project_based",
    "seasonal",
    "event_based",
]

Gender = Literal["male", "female", "other", "prefer_not_to_say", ""]
AvailabilityFrequency = Literal["flexible", "weekdays", "weekends", "evenings", "one_time", "event_based", ""]
BackgroundCheckStatus = Literal["not_required", "pending", "cleared", "failed"]
SkillProficiency = Literal["beginner", "intermediate", "expert"]
LanguageProficiency = Literal["basic", "conversational", "fluent", "native"]
DocumentCategory = Literal["resume", "id_copy", "background_check", "other"]


# ── Sub-resource schemas ──


class SkillCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    proficiency: SkillProficiency = "beginner"
    years_experience: int | None = None
    sort_order: int = 0


class SkillUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "proficiency", "sort_order"})

    name: str | None = None
    proficiency: SkillProficiency | None = None
    years_experience: int | None = None
    sort_order: int | None = None


class SkillOut(BaseModel):
    id: UUID
    name: str
    proficiency: SkillProficiency
    years_experience: int | None
    sort_order: int


class LanguageCreate(BaseModel):
    language: str = Field(..., min_length=1, max_length=100)
    proficiency: LanguageProficiency = "conversational"
    can_read: bool = True
    can_write: bool = True
    can_speak: bool = True
    sort_order: int = 0


class LanguageUpdate(UpdateIn):
    _non_null_fields = frozenset({"language", "proficiency", "can_read", "can_write", "can_speak", "sort_order"})

    language: str | None = None
    proficiency: LanguageProficiency | None = None
    can_read: bool | None = None
    can_write: bool | None = None
    can_speak: bool | None = None
    sort_order: int | None = None


class LanguageOut(BaseModel):
    id: UUID
    language: str
    proficiency: LanguageProficiency
    can_read: bool
    can_write: bool
    can_speak: bool
    sort_order: int


class CertificationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    issuing_organization: str = ""
    issue_date: date | None = None
    expiry_date: date | None = None
    sort_order: int = 0


class CertificationUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "sort_order"})
    _null_to_empty_fields = frozenset({"issuing_organization"})

    name: str | None = None
    issuing_organization: str | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    sort_order: int | None = None


class CertificationOut(BaseModel):
    id: UUID
    name: str
    issuing_organization: str
    issue_date: date | None
    expiry_date: date | None
    document_url: str = ""
    sort_order: int


class AvailabilitySlotCreate(BaseModel):
    day_of_week: int = Field(..., ge=0, le=6)
    start_time: time
    end_time: time
    sort_order: int = 0


class AvailabilitySlotUpdate(UpdateIn):
    _non_null_fields = frozenset({"day_of_week", "start_time", "end_time", "sort_order"})

    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: time | None = None
    end_time: time | None = None
    sort_order: int | None = None


class AvailabilitySlotOut(BaseModel):
    id: UUID
    day_of_week: int
    start_time: time
    end_time: time
    sort_order: int


class ReferenceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    relation: str = ""
    phone: str = ""
    email: str = ""
    years_known: int | None = None
    notes: str = ""
    sort_order: int = 0


class ReferenceUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "sort_order"})
    _null_to_empty_fields = frozenset({"relation", "phone", "email", "notes"})

    name: str | None = None
    relation: str | None = None
    phone: str | None = None
    email: str | None = None
    years_known: int | None = None
    notes: str | None = None
    sort_order: int | None = None


class ReferenceOut(BaseModel):
    id: UUID
    name: str
    relation: str
    phone: str
    email: str
    years_known: int | None
    notes: str
    sort_order: int


class DocumentOut(BaseModel):
    id: UUID
    category: DocumentCategory
    description: str
    file_url: str
    uploaded_at: datetime
    sort_order: int


# ── Volunteer role catalog ──


class VolunteerRoleOut(BaseModel):
    id: UUID
    charity_id: UUID
    slug: str
    name: str
    description: str
    icon: str
    color: str
    is_system: bool
    sort_order: int


class VolunteerRoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str | None = None
    description: str = ""
    icon: str = ""
    color: str = "slate"
    sort_order: int = 0


class VolunteerRoleUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "slug", "sort_order"})
    _null_to_empty_fields = frozenset({"description", "icon", "color"})

    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = None
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int | None = None


class PossibleRoleRef(BaseModel):
    role_id: UUID


# ── Volunteer teams (potential) ──


class VolunteerTeamMembershipOut(BaseModel):
    id: UUID  # the through-row id
    team_id: UUID
    team_slug: str
    team_name: str
    icon: str
    color: str
    role: str
    is_lead: bool
    joined_at: datetime


class VolunteerTeamAdd(BaseModel):
    team_id: UUID
    role: str = ""
    is_lead: bool = False


class VolunteerTeamUpdate(UpdateIn):
    _non_null_fields = frozenset({"is_lead"})
    _null_to_empty_fields = frozenset({"role"})

    role: str | None = None
    is_lead: bool | None = None


# ── Status log ──


class StatusTransitionRequest(BaseModel):
    to_status: VolunteerStatus
    note: str = ""


class StatusLogEntry(BaseModel):
    id: UUID
    from_status: str
    to_status: str
    changed_by_id: UUID | None
    changed_by_name: str
    changed_at: datetime
    note: str
    # Changed by the time since the last work, not by a person.
    automatic: bool = False


# ── Volunteer top-level ──


ConsentChannel = Literal["", "in_person", "paper", "online_form", "email", "phone", "other"]


class VolunteerCreate(BaseModel):
    # Identity
    first_name: str = Field(..., min_length=1, max_length=150)
    last_name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr
    phone: str = ""
    date_of_birth: date | None = None
    gender: Gender = ""
    nationality: str = ""
    national_id_number: str = ""

    # Address
    address_line1: str = ""
    address_line2: str = ""
    city: str = ""
    state: str = ""
    postcode: str = ""
    country: str = ""

    # Emergency contact
    emergency_contact_name: str = ""
    emergency_contact_relation: str = ""
    emergency_contact_phone: str = ""
    emergency_contact_email: str = ""

    # Availability
    availability_frequency: AvailabilityFrequency = ""
    hours_per_week_min: int | None = None
    hours_per_week_max: int | None = None
    willing_to_travel: bool = False
    travel_radius_km: int | None = None
    earliest_start_date: date | None = None
    commitment_months: int | None = None

    # Health
    allergies: str = ""
    medical_conditions: str = ""
    accessibility_needs: str = ""
    dietary_restrictions: str = ""

    # Background check
    background_check_status: BackgroundCheckStatus = "not_required"
    background_check_consent: bool = False

    # Motivation / interests
    motivation: str = ""
    previous_experience: str = ""
    interests: list[str] = Field(default_factory=list)
    notes_internal: str = ""

    # Agreements (boolean; backend stamps timestamp when True)
    agreed_code_of_conduct: bool = False
    agreed_data_privacy: bool = False
    agreed_photo_release: bool = False
    agreed_terms: bool = False
    consent_channel: ConsentChannel = ""

    # Type classification (drives auto status threshold)
    volunteer_type: VolunteerType = "continuous"


class VolunteerUpdate(UpdateIn):
    _non_null_fields = frozenset(
        {
            "first_name",
            "last_name",
            "email",
            "willing_to_travel",
            "background_check_status",
            "background_check_consent",
            "agreed_code_of_conduct",
            "agreed_data_privacy",
            "agreed_photo_release",
            "agreed_terms",
            "volunteer_type",
        }
    )
    _null_to_empty_fields = frozenset(
        {
            "phone",
            "gender",
            "nationality",
            "national_id_number",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "postcode",
            "country",
            "emergency_contact_name",
            "emergency_contact_relation",
            "emergency_contact_phone",
            "emergency_contact_email",
            "availability_frequency",
            "allergies",
            "medical_conditions",
            "accessibility_needs",
            "dietary_restrictions",
            "motivation",
            "previous_experience",
            "notes_internal",
            "consent_channel",
        }
    )
    _null_to_list_fields = frozenset({"interests"})

    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    date_of_birth: date | None = None
    gender: Gender | None = None
    nationality: str | None = None
    national_id_number: str | None = None

    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postcode: str | None = None
    country: str | None = None

    emergency_contact_name: str | None = None
    emergency_contact_relation: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_email: str | None = None

    availability_frequency: AvailabilityFrequency | None = None
    hours_per_week_min: int | None = None
    hours_per_week_max: int | None = None
    willing_to_travel: bool | None = None
    travel_radius_km: int | None = None
    earliest_start_date: date | None = None
    commitment_months: int | None = None

    allergies: str | None = None
    medical_conditions: str | None = None
    accessibility_needs: str | None = None
    dietary_restrictions: str | None = None

    background_check_status: BackgroundCheckStatus | None = None
    background_check_consent: bool | None = None

    motivation: str | None = None
    previous_experience: str | None = None
    interests: list[str] | None = None
    notes_internal: str | None = None

    agreed_code_of_conduct: bool | None = None
    agreed_data_privacy: bool | None = None
    agreed_photo_release: bool | None = None
    agreed_terms: bool | None = None
    consent_channel: ConsentChannel | None = None

    volunteer_type: VolunteerType | None = None


class VolunteerOut(BaseModel):
    id: UUID
    charity_id: UUID
    code: str

    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str
    photo_url: str = ""
    date_of_birth: date | None
    gender: str
    nationality: str
    national_id_number: str

    address_line1: str
    address_line2: str
    city: str
    state: str
    postcode: str
    country: str

    emergency_contact_name: str
    emergency_contact_relation: str
    emergency_contact_phone: str
    emergency_contact_email: str

    availability_frequency: str
    hours_per_week_min: int | None
    hours_per_week_max: int | None
    willing_to_travel: bool
    travel_radius_km: int | None
    earliest_start_date: date | None
    commitment_months: int | None

    allergies: str
    medical_conditions: str
    accessibility_needs: str
    dietary_restrictions: str

    background_check_status: BackgroundCheckStatus
    background_check_consent_at: datetime | None

    motivation: str
    previous_experience: str
    interests: list[str]
    notes_internal: str

    agreed_code_of_conduct_at: datetime | None
    agreed_data_privacy_at: datetime | None
    agreed_photo_release_at: datetime | None
    agreed_terms_at: datetime | None
    consent_channel: str = ""

    volunteer_type: VolunteerType
    status: VolunteerStatus
    applied_at: datetime
    reviewed_at: datetime | None
    interviewed_at: datetime | None
    approved_at: datetime | None
    activated_at: datetime | None
    deactivated_at: datetime | None
    rejected_at: datetime | None
    rejection_reason: str
    last_activity_at: datetime | None
    leaved_at: datetime | None
    leaved_reason: str

    skills: list[SkillOut] = []
    languages: list[LanguageOut] = []
    certifications: list[CertificationOut] = []
    availability_slots: list[AvailabilitySlotOut] = []
    references: list[ReferenceOut] = []
    documents: list[DocumentOut] = []
    possible_roles: list[VolunteerRoleOut] = []
    teams: list[VolunteerTeamMembershipOut] = []

    created_by_id: UUID | None
    created_at: datetime
    updated_at: datetime


class VolunteerListItem(BaseModel):
    id: UUID
    code: str
    full_name: str
    email: str
    phone: str
    status: VolunteerStatus
    volunteer_type: VolunteerType
    availability_frequency: str
    photo_url: str = ""
    applied_at: datetime
    last_activity_at: datetime | None = None
    created_at: datetime
    possible_role_slugs: list[str] = []
    team_slugs: list[str] = []


class VolunteerListOut(BaseModel):
    count: int
    results: list[VolunteerListItem]
