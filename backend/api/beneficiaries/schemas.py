"""Pydantic schemas for the beneficiary module."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from api.common_schemas import UpdateIn

Gender = Literal["male", "female", "other", ""]
Vulnerability = Literal[
    "none", "orphan", "widow", "disabled", "elderly", "chronic", "single_parent", "unaccompanied_minor"
]
BenStatus = Literal["registered", "verified", "served", "inactive", "archived"]
HouseholdStatus = Literal["draft", "registered", "verified", "served", "inactive"]


# ── Individuals ──


class BeneficiaryCreate(BaseModel):
    household_id: UUID | None = None
    first_name: str = Field(..., min_length=1, max_length=150)
    last_name: str = ""
    date_of_birth: date | None = None
    gender: Gender = ""
    relation: str = ""
    is_head: bool = False
    community: str = ""
    national_id_number: str = ""
    document_type: str = ""
    phone: str = ""
    marital_status: str = ""
    language: str = ""
    vulnerability: Vulnerability = "none"
    disability_type: str = ""
    tags: list[str] = []
    status: BenStatus = "registered"
    notes: str = ""
    # The person agreed to their data being recorded (stamps consent_data_at).
    consent_data: bool = False


class BeneficiaryUpdate(UpdateIn):
    _non_null_fields = frozenset({"first_name", "is_head", "vulnerability", "status"})
    _null_to_empty_fields = frozenset(
        {
            "last_name",
            "gender",
            "relation",
            "community",
            "national_id_number",
            "document_type",
            "phone",
            "marital_status",
            "language",
            "disability_type",
            "notes",
        }
    )
    _null_to_list_fields = frozenset({"tags"})

    household_id: UUID | None = None
    first_name: str | None = Field(None, min_length=1, max_length=150)
    last_name: str | None = None
    date_of_birth: date | None = None
    gender: Gender | None = None
    relation: str | None = None
    is_head: bool | None = None
    community: str | None = None
    national_id_number: str | None = None
    document_type: str | None = None
    phone: str | None = None
    marital_status: str | None = None
    language: str | None = None
    vulnerability: Vulnerability | None = None
    disability_type: str | None = None
    tags: list[str] | None = None
    status: BenStatus | None = None
    notes: str | None = None


class NoteOut(BaseModel):
    id: UUID
    note: str
    created_by_id: UUID | None
    created_by_name: str
    created_at: datetime


class NoteCreate(BaseModel):
    note: str


class BeneficiaryOut(BaseModel):
    id: UUID
    household_id: UUID | None
    code: str
    first_name: str
    last_name: str
    full_name: str
    date_of_birth: date | None
    age: int | None
    # Without a date of birth: the year a household assessment's roster gave, and `age` from it (an estimate).
    birth_year: int | None = None
    age_estimated: bool = False
    gender: str
    relation: str
    is_head: bool
    community: str
    national_id_number: str
    document_type: str
    phone: str
    marital_status: str
    language: str
    vulnerability: str
    disability_type: str
    source: str
    tags: list[str]
    status: str
    leaved_at: datetime | None
    leaved_reason: str
    notes: str
    consent_data_at: datetime | None = None
    # Only on a single record's read, for readers of ID numbers: others with the same number whom they may see.
    possible_duplicate_ids: list[UUID] | None = None
    created_at: datetime
    # The version an edit form sends back as `If-Match` (stale-save check).
    updated_at: datetime | None = None
    # Sensitive fields were blanked: the caller lacks beneficiaries.view_sensitive.
    sensitive_hidden: bool = False


class BeneficiaryListOut(BaseModel):
    count: int
    results: list[BeneficiaryOut]


class BeneficiaryLookupItem(BaseModel):
    """A compact search hit for field work: who, which household, when they last got aid."""

    id: UUID
    code: str
    full_name: str
    age: int | None
    gender: str
    status: str
    phone: str
    household_id: UUID | None
    household_code: str
    household_head_name: str
    household_member_count: int | None
    # Latest "distributed" aid to the person or their household.
    last_aid_at: date | None
    last_aid_type: str
    sensitive_hidden: bool = False


class BeneficiaryLookupOut(BaseModel):
    count: int
    results: list[BeneficiaryLookupItem]


class StatusTransitionRequest(BaseModel):
    to_status: BenStatus
    note: str = ""


class StatusLogEntry(BaseModel):
    id: UUID
    from_status: str
    to_status: str
    changed_by_id: UUID | None
    changed_by_name: str
    changed_at: datetime
    note: str


# ── Households ──


class HouseholdCreate(BaseModel):
    head_name: str = Field(..., min_length=1, max_length=255)
    phone: str = ""
    email: str = ""
    community: str = ""
    address: str = ""
    district: str = ""
    city: str = ""
    country: str = ""
    family_size: int | None = None
    is_refugee: bool = False
    female_headed: bool = False
    income_level: str = ""
    shelter_type: str = ""
    status: HouseholdStatus = "registered"
    notes: str = ""


class HouseholdUpdate(UpdateIn):
    _non_null_fields = frozenset({"head_name", "is_refugee", "female_headed", "status"})
    _null_to_empty_fields = frozenset(
        {
            "phone",
            "email",
            "community",
            "address",
            "district",
            "city",
            "country",
            "income_level",
            "shelter_type",
            "notes",
        }
    )

    head_name: str | None = Field(None, min_length=1, max_length=255)
    phone: str | None = None
    email: str | None = None
    community: str | None = None
    address: str | None = None
    district: str | None = None
    city: str | None = None
    country: str | None = None
    family_size: int | None = None
    is_refugee: bool | None = None
    female_headed: bool | None = None
    income_level: str | None = None
    shelter_type: str | None = None
    status: HouseholdStatus | None = None
    notes: str | None = None


class HouseholdOut(BaseModel):
    id: UUID
    code: str
    head_name: str
    phone: str
    email: str
    community: str
    address: str
    district: str
    city: str
    country: str
    family_size: int | None
    is_refugee: bool
    female_headed: bool
    income_level: str
    shelter_type: str
    status: str
    member_count: int
    notes: str
    created_at: datetime
    updated_at: datetime | None = None
    # Sensitive fields were blanked: the caller lacks beneficiaries.view_sensitive.
    sensitive_hidden: bool = False


class HouseholdDetailOut(HouseholdOut):
    members: list[BeneficiaryOut]


class HouseholdListOut(BaseModel):
    count: int
    results: list[HouseholdOut]


# ── Counts ──


class BeneficiaryCounts(BaseModel):
    households: int
    individuals: int
    by_community: dict[str, int]
    by_vulnerability: dict[str, int]


class AidTypeReach(BaseModel):
    aid_type: str
    count: int
    value: float


class CurrencyTotal(BaseModel):
    currency_code: str
    total: float


class ReachReport(BaseModel):
    total_distributions: int
    unique_individuals_reached: int
    unique_households_reached: int
    total_value: float
    value_by_currency: list[CurrencyTotal] = []
    by_aid_type: list[AidTypeReach]
    individuals: int
    households: int
    by_community: dict[str, int]
    by_vulnerability: dict[str, int]


# ── Bulk import ──


class ImportRow(BaseModel):
    first_name: str = ""
    last_name: str = ""
    gender: str = ""
    date_of_birth: str = ""
    community: str = ""
    national_id_number: str = ""
    phone: str = ""
    vulnerability: str = ""
    relation: str = ""
    household_code: str = ""
    household_head: str = ""


class ImportPreviewRow(BaseModel):
    row: int
    data: ImportRow
    valid: bool
    errors: list[str] = []
    duplicate: bool = False


class ImportPreviewOut(BaseModel):
    total: int
    valid_count: int
    error_count: int
    duplicate_count: int
    columns_detected: list[str]
    rows: list[ImportPreviewRow]


class ImportCommitIn(BaseModel):
    rows: list[ImportRow]


class ImportCommitOut(BaseModel):
    households_created: int
    beneficiaries_created: int


# ── Distributions (aid records + signature) ──

AidType = Literal[
    "food_parcel",
    "cash",
    "winter_kit",
    "school_kit",
    "qurbani",
    "hygiene_kit",
    "medical",
    "voucher",
    "rent_support",
    "shelter",
    "other",
]
DistStatus = Literal["planned", "distributed", "cancelled"]


class DistributionCreate(BaseModel):
    beneficiary_id: UUID | None = None
    household_id: UUID | None = None
    aid_type: AidType = "food_parcel"
    description: str = ""
    quantity: float = 1
    unit: str = ""
    value: float | None = None
    currency_code: str | None = None
    distributed_at: date | None = None
    distributed_by_id: UUID | None = None
    id_verified: bool = False
    status: DistStatus = "distributed"
    notes: str = ""


class DistributionUpdate(UpdateIn):
    _non_null_fields = frozenset({"aid_type", "quantity", "id_verified", "status"})
    _null_to_empty_fields = frozenset({"description", "unit", "notes"})

    beneficiary_id: UUID | None = None
    household_id: UUID | None = None
    aid_type: AidType | None = None
    description: str | None = None
    quantity: float | None = None
    unit: str | None = None
    value: float | None = None
    currency_code: str | None = None
    distributed_at: date | None = None
    distributed_by_id: UUID | None = None
    id_verified: bool | None = None
    status: DistStatus | None = None
    notes: str | None = None


class DistributionOut(BaseModel):
    id: UUID
    beneficiary_id: UUID | None
    beneficiary_name: str
    household_id: UUID | None
    household_code: str
    aid_type: str
    description: str
    quantity: float
    unit: str
    value: float | None
    currency_code: str
    distributed_at: date | None
    distributed_by_id: UUID | None
    distributed_by_name: str
    id_verified: bool
    signature_url: str
    signed_at: datetime | None
    status: str
    notes: str
    created_at: datetime


class SignedListOut(BaseModel):
    """The stored photo or scan of a distribution's signed paper list: a sensitive file of the Files registry."""

    file_id: UUID


class DistributionListOut(BaseModel):
    count: int
    results: list[DistributionOut]


# ── Feedback / CFM ──

FeedbackType = Literal["complaint", "suggestion", "appreciation", "question", "request", "support_cut"]
FeedbackChannel = Literal["in_person", "phone", "form", "email", "other"]
FeedbackStatus = Literal["new", "in_review", "resolved", "closed"]


class FeedbackCreate(BaseModel):
    beneficiary_id: UUID | None = None
    household_id: UUID | None = None
    type: FeedbackType = "suggestion"
    channel: FeedbackChannel = "in_person"
    category: str = ""
    subject: str = ""
    message: str = ""
    is_sensitive: bool = False
    satisfaction: int | None = Field(None, ge=1, le=5)
    contact_name: str = ""
    contact_phone: str = ""
    assigned_to_id: UUID | None = None
    status: FeedbackStatus = "new"


class FeedbackUpdate(UpdateIn):
    _non_null_fields = frozenset({"type", "status", "is_sensitive"})
    _null_to_empty_fields = frozenset({"category", "resolution"})

    type: FeedbackType | None = None
    category: str | None = None
    status: FeedbackStatus | None = None
    assigned_to_id: UUID | None = None
    resolution: str | None = None
    is_sensitive: bool | None = None
    satisfaction: int | None = Field(None, ge=1, le=5)


class FeedbackOut(BaseModel):
    id: UUID
    beneficiary_id: UUID | None
    beneficiary_name: str
    household_id: UUID | None
    household_code: str
    type: str
    channel: str
    category: str
    subject: str
    message: str
    is_sensitive: bool
    status: str
    assigned_to_id: UUID | None
    assigned_to_name: str
    resolution: str
    resolved_at: datetime | None
    satisfaction: int | None
    contact_name: str
    contact_phone: str
    source: str
    created_at: datetime
    # Complainant contact (and sensitive content) blanked for people who don't handle feedback.
    sensitive_hidden: bool = False


class FeedbackListOut(BaseModel):
    count: int
    results: list[FeedbackOut]


class FeedbackCounts(BaseModel):
    total: int
    open: int
    resolved: int
    avg_satisfaction: float | None
    by_type: dict[str, int]


class PublicFeedbackIn(BaseModel):
    charity_id: UUID
    type: FeedbackType = "suggestion"
    message: str = Field(..., min_length=1, max_length=5000)
    contact_name: str = Field("", max_length=255)
    contact_phone: str = Field("", max_length=50)
    satisfaction: int | None = Field(None, ge=1, le=5)


class PublicFeedbackFormOut(BaseModel):
    """What the public feedback page may show: the organization's branding."""

    charity_name: str
    charity_logo_url: str
    charity_privacy_url: str = ""
    charity_color: str = ""
