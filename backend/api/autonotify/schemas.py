"""Request and response shapes of the automatic-notification settings screen."""

from datetime import datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Locale = Literal["en", "tr", "ar"]
ChannelName = Literal["email", "bell"]


class TemplateText(BaseModel):
    subject: str
    body: str


class EffectiveTemplate(TemplateText):
    # The fields staff rewrote (at the organization or this scope); the rest are the built-in text.
    customized: list[str]


class PlaceholderOut(BaseModel):
    key: str
    label_key: str
    sample: dict[str, str]  # per language, for the editor's hints


class ButtonOut(BaseModel):
    key: str
    label: dict[str, str]
    primary: bool


class OverriddenOut(BaseModel):
    org: bool
    scope: bool


class RuleStateOut(BaseModel):
    """The organization's own rule as it applies (offset_minutes null for immediate rules)."""

    enabled: bool
    offset_minutes: int | None
    channels: list[str]


class RuleOut(BaseModel):
    key: str
    label_key: str
    description_key: str
    module: str | None
    record_kind: str
    record_kind_label_key: str
    category: Literal["transactional", "reminder"]
    trigger: Literal["offset", "immediate"]
    anchor: str | None
    anchor_label_key: str | None
    offset_minutes: int | None
    default_offset_minutes: int | None
    min_offset_minutes: int | None
    max_offset_minutes: int | None
    audience: str
    audience_label_key: str
    audience_is_staff: bool
    enabled: bool
    default_enabled: bool
    channels: list[str]
    allowed_channels: list[str]
    default_channels: list[str]
    quiet_hours: bool
    unsubscribe_link: bool
    # True for transactional rules: the editor shows that the text must stay transactional (no promotion).
    transactional_note: bool
    repeatable: bool
    has_attachments: bool
    templates: dict[str, EffectiveTemplate]
    default_templates: dict[str, TemplateText]
    placeholders: list[PlaceholderOut]
    buttons: list[ButtonOut]
    scope: str | None
    scope_kinds: list[str]
    overridden: OverriddenOut
    # A scoped rule (`?scope=`): the organization-wide state it departs from; null for the org-wide rule.
    org_state: RuleStateOut | None
    updated_at: datetime | None


class TemplatePatch(BaseModel):
    """A field left out keeps its value; null puts the built-in text back."""

    model_config = ConfigDict(extra="forbid")

    subject: str | None = None
    body: str | None = None


class RuleUpdate(BaseModel):
    """A field left out keeps its value; null inherits again (the built-in rule, or the organization's for a scope)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    offset_minutes: int | None = None
    channels: list[ChannelName] | None = None
    # A language set to null drops all its rewritten fields.
    templates: dict[Locale, TemplatePatch | None] | None = None


class PreviewIn(BaseModel):
    """Preview (or "send to me") the rule as it applies, or with an unsaved draft of one language."""

    model_config = ConfigDict(extra="forbid")

    locale: Locale | None = None
    draft: TemplatePatch | None = None


class PreviewOut(BaseModel):
    locale: str
    subject: str
    body_text: str
    body_html: str


class TestSent(BaseModel):
    sent_to: str  # the requester's own address, masked


class SettingsOut(BaseModel):
    quiet_hours_enabled: bool
    quiet_start: str  # "HH:MM", the organization's time zone
    quiet_end: str
    daily_cap: int
    sender_name: str  # "" = the organization's name
    reply_to: str
    timezone: str
    default_locale: str
    retention_days: int
    updated_at: datetime | None


class SettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quiet_hours_enabled: bool
    quiet_start: time
    quiet_end: time
    daily_cap: int = Field(ge=1, le=100_000)
    # Letters, digits, spaces and . , & ' ( ) - only (422 error.autonotify.invalid_sender_name otherwise).
    sender_name: str = Field("", max_length=80)
    reply_to: EmailStr | Literal[""] = ""


class LogRow(BaseModel):
    id: int
    rule_key: str
    rule_label_key: str | None
    record_kind: str
    record_id: str
    # Read live, only for viewers who may see that kind of record (else null); never an address.
    record_label: str | None
    recipient_ref: str
    recipient_name: str | None
    channel: str
    occurrence: str
    category: str
    status: str
    reason: str
    # E-mail rows: the mailer's own state (queued, sent, failed); null for the bell.
    delivery: str | None
    locale: str
    due_at: datetime
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LogPage(BaseModel):
    items: list[LogRow]
    total: int
    page: int
    page_size: int


class UnsubscribeOut(BaseModel):
    charity_name: str
    unsubscribed: bool
