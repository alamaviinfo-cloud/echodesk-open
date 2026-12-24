from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

Kind = Literal["volunteer", "beneficiary"]
FieldType = Literal["text", "long_text", "email", "phone", "number", "date", "select", "multi_select", "yes_no", "file"]
SubmissionStatus = Literal["new", "accepted", "rejected", "duplicate"]
PublicStatus = Literal["received", "accepted", "closed"]
Language = Literal["en", "tr", "ar"]
TemplateKey = Literal["volunteer_standard"]


# ── Forms (staff) ──


class FieldTranslation(BaseModel):
    label: str = Field("", max_length=200)
    help_text: str = Field("", max_length=300)
    # Labels of the question's options in this language, in their order (empty = the options themselves).
    options: list[str] = Field(default_factory=list, max_length=50)


class FormTranslation(BaseModel):
    title: str = Field("", max_length=200)
    intro: str = Field("", max_length=5000)
    thank_you_text: str = Field("", max_length=2000)
    consent_text: str = Field("", max_length=10000)


class FormFieldIn(BaseModel):
    # Existing field id to keep it (answers being typed on the public page refer to it); none = new.
    id: UUID | None = None
    maps_to: str = Field("", max_length=40)
    label: str = Field(..., min_length=1, max_length=200)
    help_text: str = Field("", max_length=300)
    field_type: FieldType = "text"
    options: list[str] = Field(default_factory=list, max_length=50)
    required: bool = False
    is_sensitive: bool = False
    # The other languages of the form (`ApplicationForm.language` is the one above).
    translations: dict[Language, FieldTranslation] = Field(default_factory=dict)


class FormFieldOut(BaseModel):
    id: UUID
    maps_to: str
    label: str
    help_text: str
    field_type: FieldType
    options: list[str]
    required: bool
    is_sensitive: bool
    # Effective sensitivity (standard fields follow the record's own rules) and whether it can be removed.
    sensitive: bool
    locked: bool
    translations: dict[str, Any] = Field(default_factory=dict)


class FormTargets(BaseModel):
    # Volunteer forms only: accepted applicants get this role and join this team.
    volunteer_role_id: UUID | None = None
    team_id: UUID | None = None


class FormCreate(FormTargets):
    kind: Kind
    # A ready-made form (`GET /application-forms/templates`): its questions and texts in tr/en/ar;
    # anything else sent here (title, targets, notify list) is kept. Without one, `title` is required.
    template: TemplateKey | None = None
    # The language of the texts below; None = the organization's language.
    language: Language | None = None
    translations: dict[Language, FormTranslation] = Field(default_factory=dict)
    title: str = Field("", max_length=200)
    intro: str = Field("", max_length=5000)
    thank_you_text: str = Field("", max_length=2000)
    # Empty = the default privacy notice for the kind.
    consent_text: str = Field("", max_length=10000)
    is_active: bool = True
    notify_user_ids: list[UUID] = Field(default_factory=list, max_length=50)
    # None = the default questions for the kind.
    fields: list[FormFieldIn] | None = Field(None, max_length=60)


class FormUpdate(FormTargets):
    language: Language | None = None
    translations: dict[Language, FormTranslation] | None = None
    title: str | None = Field(None, min_length=1, max_length=200)
    intro: str | None = Field(None, max_length=5000)
    thank_you_text: str | None = Field(None, max_length=2000)
    consent_text: str | None = Field(None, min_length=1, max_length=10000)
    is_active: bool | None = None
    notify_user_ids: list[UUID] | None = Field(None, max_length=50)
    fields: list[FormFieldIn] | None = Field(None, min_length=1, max_length=60)


class FormCounts(BaseModel):
    new: int = 0
    duplicate: int = 0
    total: int = 0


class FormOut(BaseModel):
    id: UUID
    kind: Kind
    language: str = "en"
    translations: dict[str, Any] = Field(default_factory=dict)
    title: str
    intro: str
    thank_you_text: str
    consent_text: str
    is_active: bool
    public_token: str
    volunteer_role_id: UUID | None
    volunteer_role_name: str
    team_id: UUID | None
    team_name: str
    notify_user_ids: list[UUID]
    fields: list[FormFieldOut]
    counts: FormCounts
    created_at: datetime
    updated_at: datetime


class FormTemplateOut(BaseModel):
    key: str
    kind: Kind
    # {tr, en, ar}
    title: dict[str, str]
    question_count: int


class CatalogField(BaseModel):
    key: str
    field_type: FieldType
    choices: list[str]
    sensitive: bool
    locked: bool


class DefaultField(BaseModel):
    key: str
    required: bool


class CatalogOut(BaseModel):
    kind: Kind
    fields: list[CatalogField]
    default_fields: list[DefaultField]
    default_consent_text: str
    default_thank_you_text: str


# ── Applications (staff) ──


class RecordRef(BaseModel):
    type: Literal["volunteer", "beneficiary"]
    id: UUID
    code: str
    name: str
    status: str
    household_id: UUID | None = None
    available: bool = True


class AnswerOut(BaseModel):
    field_id: str
    label: str
    field_type: FieldType
    maps_to: str
    sensitive: bool
    value: Any = None
    # The value is kept on the record, not copied into the application.
    on_record: bool = False
    # Withheld from this reader (no *.view_sensitive).
    hidden: bool = False


class FileOut(BaseModel):
    field_id: str
    label: str
    file_id: UUID | None
    name: str
    size: int | None
    mime_type: str
    download_url: str
    hidden: bool = False


class SubmissionRow(BaseModel):
    id: UUID
    kind: Kind
    form_id: UUID | None
    form_title: str
    reference_code: str
    applicant_name: str
    contact_email: str
    contact_phone: str
    contact_hidden: bool
    status: SubmissionStatus
    created_record: bool
    duplicate_reason: str
    record: RecordRef | None
    file_count: int
    # The language the applicant used ("" = the form's own).
    language: str = ""
    # Staff asked the applicant for documents and are waiting for them.
    documents_requested: bool = False
    created_at: datetime
    reviewed_at: datetime | None


class SubmissionDetail(SubmissionRow):
    answers: list[AnswerOut]
    files: list[FileOut]
    missing_documents: str = ""
    missing_documents_at: datetime | None = None
    review_note: str
    reviewed_by_name: str
    consent_at: datetime
    consent_text: str


class SubmissionPage(BaseModel):
    count: int
    results: list[SubmissionRow]


class ReviewIn(BaseModel):
    note: str = Field("", max_length=5000)


class DocumentsIn(BaseModel):
    # What the applicant should send, as staff write it (sent in the e-mail as written); "" = nothing outstanding.
    text: str = Field("", max_length=2000)


class KindCounts(BaseModel):
    new: int = 0
    duplicate: int = 0
    accepted: int = 0
    rejected: int = 0


class CountsOut(BaseModel):
    volunteer: KindCounts | None = None
    beneficiary: KindCounts | None = None


# ── Public ──


class PublicField(BaseModel):
    id: UUID
    label: str
    help_text: str
    field_type: FieldType
    # The values an answer holds, and what the applicant reads for each in the form's language.
    options: list[str]
    option_labels: list[str] = Field(default_factory=list)
    required: bool
    maps_to: str


class PublicLimits(BaseModel):
    max_file_mb: int
    max_files: int
    accepted_types: list[str]


class PublicFormOut(BaseModel):
    kind: Kind
    # The language of the texts below, and the languages the form can be read in (its own first).
    language: str = "en"
    languages: list[str] = Field(default_factory=list)
    title: str
    intro: str
    consent_text: str
    charity_name: str
    charity_logo_url: str
    charity_privacy_url: str
    # The organization's brand colour ("" = none chosen).
    charity_color: str = ""
    fields: list[PublicField]
    ticket: str
    limits: PublicLimits


class PublicSubmitResult(BaseModel):
    reference_code: str
    thank_you_text: str
    # Which contact the status page will ask for ("phone" | "email" | "").
    status_contact: str


class PublicStatusOut(BaseModel):
    status: PublicStatus
    charity_name: str
    charity_logo_url: str
    submitted_on: date
