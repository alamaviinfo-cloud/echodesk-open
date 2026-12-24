"""Request/response schemas of the survey API.

Texts are `{"tr": …, "en": …, "ar": …}` dicts; a version's definition is checked by `api.surveys.definition`,
not here, so its errors can name the section/question at fault.
"""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

Lang = Literal["en", "tr", "ar"]
Purpose = Literal["needs_assessment", "satisfaction", "pdm", "internal", "other"]
Status = Literal["draft", "open", "closed"]
Channel = Literal["internal", "field", "public"]
Template = Literal["blank", "needs_assessment", "satisfaction", "pdm", "staff"]
Texts = dict[str, str]


class SurveyCreate(BaseModel):
    title: Texts
    purpose: Purpose = "other"
    # Not given: the organization's language.
    languages: list[Lang] | None = Field(None, min_length=1, max_length=3)
    default_language: Lang | None = None
    template: Template = "blank"


class SurveyUpdate(BaseModel):
    title: Texts | None = None
    description: Texts | None = None
    thank_you: Texts | None = None
    consent_text: Texts | None = None
    purpose: Purpose | None = None
    internal_enabled: bool | None = None
    audience_role_ids: list[UUID] | None = Field(None, max_length=100)
    audience_team_ids: list[UUID] | None = Field(None, max_length=100)
    field_enabled: bool | None = None
    collector_ids: list[UUID] | None = Field(None, max_length=500)
    public_enabled: bool | None = None
    anonymous: bool | None = None
    one_response_per_person: bool | None = None
    link_beneficiary: bool | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    retention_days: int | None = Field(None, ge=30, le=3650)


class DefinitionIn(BaseModel):
    definition: dict[str, Any]
    languages: list[Lang] | None = Field(None, min_length=1, max_length=3)
    default_language: Lang | None = None


class Person(BaseModel):
    id: UUID
    name: str


class VersionSummary(BaseModel):
    id: UUID
    number: int
    created_at: datetime
    response_count: int


class VersionOut(VersionSummary):
    definition: dict[str, Any]


class SurveyOut(BaseModel):
    id: UUID
    title: Texts
    description: Texts
    thank_you: Texts
    consent_text: Texts
    purpose: Purpose
    status: Status
    languages: list[Lang]
    default_language: Lang
    internal_enabled: bool
    audience_role_ids: list[UUID]
    audience_team_ids: list[UUID]
    field_enabled: bool
    collectors: list[Person]
    public_enabled: bool
    public_token: str
    anonymous: bool
    one_response_per_person: bool
    link_beneficiary: bool
    opens_at: datetime | None
    closes_at: datetime | None
    retention_days: int | None
    version: VersionOut
    versions: list[VersionSummary]
    response_count: int
    last_response_at: datetime | None
    created_at: datetime
    updated_at: datetime
    created_by_name: str


class SurveyListItem(BaseModel):
    id: UUID
    title: Texts
    purpose: Purpose
    status: Status
    languages: list[Lang]
    default_language: Lang
    internal_enabled: bool
    field_enabled: bool
    public_enabled: bool
    response_count: int
    last_response_at: datetime | None
    version_number: int
    created_at: datetime


# ── collecting ──


class CollectVersion(BaseModel):
    id: UUID
    number: int
    definition: dict[str, Any]


class CollectSurvey(BaseModel):
    id: UUID
    title: Texts
    description: Texts
    thank_you: Texts
    purpose: Purpose
    status: Status
    modes: list[Literal["internal", "field"]]
    languages: list[Lang]
    default_language: Lang
    version: CollectVersion
    anonymous: bool
    one_response_per_person: bool
    answered: bool
    link_beneficiary: bool
    closes_at: datetime | None


class DevicePreference(BaseModel):
    # The person collects on a device they share: the app keeps no offline copy on it.
    shared: bool


class MineOut(BaseModel):
    device: DevicePreference
    surveys: list[CollectSurvey]


# A definition has at most 300 questions: a bigger map is not an honest answer.
MAX_ANSWER_KEYS = 300


class ResponseIn(BaseModel):
    client_uuid: UUID
    version_id: UUID
    channel: Literal["internal", "field"]
    language: Lang = "en"
    answers: dict[str, Any] = Field(default_factory=dict, max_length=MAX_ANSWER_KEYS)
    beneficiary_id: UUID | None = None
    household_id: UUID | None = None
    location_label: str = Field("", max_length=120)
    started_at: datetime | None = None
    submitted_at: datetime | None = None


class SyncItem(ResponseIn):
    survey_id: UUID


class SyncIn(BaseModel):
    responses: list[SyncItem] = Field(..., min_length=1, max_length=50)


class ResponseAck(BaseModel):
    id: UUID
    client_uuid: UUID | None
    duplicate: bool


class SyncResult(BaseModel):
    client_uuid: UUID
    status: Literal["created", "duplicate", "rejected"]
    response_id: UUID | None = None
    error: str | None = None
    question_key: str | None = None


class SyncOut(BaseModel):
    results: list[SyncResult]


class MediaOut(BaseModel):
    media_id: UUID
    client_media_id: UUID


# ── results ──


class OptionCount(BaseModel):
    value: str
    label: Texts
    count: int


class Stats(BaseModel):
    count: int
    mean: float | None
    min: float | None
    max: float | None
    median: float | None


class ValueCount(BaseModel):
    value: float
    count: int


class TextSample(BaseModel):
    response_id: UUID
    value: str
    submitted_at: datetime


class DateRange(BaseModel):
    min: str | None
    max: str | None


class Point(BaseModel):
    lat: float
    lng: float
    response_id: UUID


class QuestionResult(BaseModel):
    key: str
    type: str
    text: Texts
    section_key: str
    sensitive: bool
    removed: bool
    answered: int
    hidden: bool
    options: list[OptionCount] = Field(default_factory=list)
    stats: Stats | None = None
    distribution: list[ValueCount] = Field(default_factory=list)
    texts: list[TextSample] = Field(default_factory=list)
    dates: DateRange | None = None
    points: list[Point] = Field(default_factory=list)
    media_count: int = 0


class DayCount(BaseModel):
    date: date
    count: int


class ChannelCounts(BaseModel):
    internal: int
    field: int
    public: int


class VersionCount(BaseModel):
    id: UUID
    number: int
    response_count: int


class FilterOptions(BaseModel):
    collectors: list[Person]
    locations: list[str]


class ResultsOut(BaseModel):
    total: int
    by_channel: ChannelCounts
    by_day: list[DayCount]
    versions: list[VersionCount]
    filter_options: FilterOptions
    questions: list[QuestionResult]


class Column(BaseModel):
    key: str
    type: str
    text: Texts
    sensitive: bool


class ResponseRow(BaseModel):
    id: UUID
    version_number: int
    channel: Channel
    submitted_at: datetime
    received_at: datetime
    language: str
    collector: Person | None
    respondent: Person | None
    beneficiary: Person | None
    household: Person | None
    location_label: str
    latitude: float | None
    longitude: float | None
    answers: dict[str, Any]


class ResponsePage(BaseModel):
    items: list[ResponseRow]
    total: int
    columns: list[Column]


class ResponseDetail(ResponseRow):
    definition: dict[str, Any]


class ResponseLinksIn(BaseModel):
    beneficiary_id: UUID | None = None
    household_id: UUID | None = None
    location_label: str | None = Field(None, max_length=120)


class PreviewAnswer(BaseModel):
    key: str
    text: Texts
    value: Any


class RecordResponse(BaseModel):
    id: UUID
    survey_id: UUID
    survey_title: Texts
    default_language: str
    version_number: int
    channel: Channel
    submitted_at: datetime
    collector_name: str
    preview: list[PreviewAnswer]


class RecordResponsePage(BaseModel):
    items: list[RecordResponse]
    total: int


# ── public ──


class PublicSurveyOut(BaseModel):
    title: Texts
    description: Texts
    thank_you: Texts
    consent_text: Texts
    languages: list[Lang]
    default_language: Lang
    anonymous: bool
    one_response_per_person: bool
    charity_name: str
    charity_logo_url: str
    charity_privacy_url: str
    version: CollectVersion
    ticket: str


class PublicResponseIn(BaseModel):
    version_id: UUID
    language: Lang = "en"
    answers: dict[str, Any] = Field(default_factory=dict, max_length=MAX_ANSWER_KEYS)
    consent: bool = False
    ticket: str = Field("", max_length=500)
    respondent_key: str = Field("", max_length=64)
    website: str = Field("", max_length=200)
    client_uuid: UUID | None = None


class PublicResponseOut(BaseModel):
    thank_you: Texts
