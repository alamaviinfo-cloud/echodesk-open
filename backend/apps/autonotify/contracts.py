"""What a module declares so the engine can send its automatic notifications .

A module ships `apps/<app>/autonotify.py` with two tuples:

    RECORD_KINDS = (RecordKind(key="orphans.task", module="orphans", load=..., audiences=(...), ...),)
    RULES = (RuleSpec(key="orphans.task_opened", record_kind="orphans.task", trigger=IMMEDIATE, ...),)

The engine never imports module internals: it loads records, reads their dates, resolves recipients, fills
placeholders and asks for links and attachments only through these callables, always for one charity, at send
time (nothing personal is stored in a rule or in the send log). Every callable is sync.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from apps.mailer.attachments import Attachment

__all__ = [
    "Anchor",
    "Attachment",
    "Audience",
    "Deadline",
    "LinkButton",
    "Placeholder",
    "Recipient",
    "RecordKind",
    "RuleSpec",
    "Template",
]

# Channels. E-mail is always allowed; the bell only where a rule names it, and only for the organization's own staff.
EMAIL, BELL = "email", "bell"
CHANNELS = (EMAIL, BELL)

# Categories. Transactional messages (a receipt, a decision, documents asked for) always go: no opt-out, no quiet
# hours, no daily cap. Reminders honour all three, and their e-mails carry an unsubscribe link.
TRANSACTIONAL, REMINDER = "transactional", "reminder"
CATEGORIES = (TRANSACTIONAL, REMINDER)

# Triggers. `offset`: the runner sends when "anchor date ± offset" comes (every 5 minutes). `immediate`: the module
# fires the rule from its service (`apps.autonotify.engine.fire`).
OFFSET, IMMEDIATE = "offset", "immediate"

# Every rule ships its texts in these languages.
LOCALES = ("en", "tr", "ar")


@dataclass(frozen=True)
class Recipient:
    """One person a notification goes to, read from the record at send time."""

    # Stable within the record kind and never reused: "applications.application:<uuid>", "user:<uuid>" for staff.
    # The send log and the dedupe key hold only this, never an address.
    ref: str
    name: str = ""
    email: str = ""
    # "" = the organization's default language.
    locale: str = ""
    # None = the source keeps no consent record; False = withdrawn or never given: no e-mail but transactional ones.
    consent_email: bool | None = None
    # Placeholder values that depend on the person ({"first_name": "Alex"} is filled by the engine from `name`).
    values: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Anchor:
    """A date a rule can count from: "3 days before the task is due" (`due`, offset -4320)."""

    key: str
    label_key: str
    # record -> aware datetime, None while the record has no such date. Build it in the organization's time zone
    # where only a date or a wall-clock time exists (`apps.autonotify.times.at_local`).
    at: Callable[[Any], datetime | None]


@dataclass(frozen=True)
class Audience:
    key: str
    label_key: str
    # record -> recipients, read now. Must only return people of the record's own charity.
    resolve: Callable[[Any], Iterable[Recipient]]
    # Recipients are the organization's own staff (reviewers, the responsible worker): the editor says so.
    staff: bool = False


@dataclass(frozen=True)
class Placeholder:
    """A `{key}` a template may use. `sample` fills the preview (never real data); a mapping is per language."""

    key: str
    label_key: str
    sample: str | Mapping[str, str] = ""


@dataclass(frozen=True)
class RecordKind:
    key: str  # "<app>.<what>", e.g. "applications.application"
    label_key: str
    # (charity, [record ids]) -> {id: record}, only rows of that charity (an id of another org is simply missing).
    load: Callable[[Any, list[str]], Mapping[str, Any]]
    # The module it belongs to (`apps.modules.catalog`): nothing is sent while it is off. None = always on.
    module: str | None = None
    # record -> its id as stored in the send log (default: str(record.pk)).
    record_id: Callable[[Any], str] | None = None
    # record -> its charity id (default: record.charity_id). The engine and the API drop any record `load` or
    # `candidates` hand back whose charity is not the organization asked for (tenant guard).
    charity_id: Callable[[Any], Any] | None = None
    anchors: tuple[Anchor, ...] = ()
    audiences: tuple[Audience, ...] = ()
    placeholders: tuple[Placeholder, ...] = ()
    # (record, locale) -> {placeholder: text} read at send time (dates already formatted for the language).
    values: Callable[[Any, str], Mapping[str, str]] | None = None
    # (record, recipient, locale) -> {link key: absolute URL}; a key the rule shows as a button. Made at send time
    # (a link can carry a fresh signed token). A missing key = no button.
    links: Callable[[Any, Recipient, str], Mapping[str, str]] | None = None
    # (record, locale) -> [(label, value)] detail lines under the text ("Date", "Place"…).
    details: Callable[[Any, str], Sequence[tuple[str, str]]] | None = None
    # locale -> sample detail lines for the preview.
    sample_details: Callable[[str], Sequence[tuple[str, str]]] | None = None
    # (charity, anchor key, start, end) -> records whose anchor falls in [start, end] (aware datetimes). May return
    # a few more (whole days): the engine checks each record's anchor itself. Needed by offset rules only.
    candidates: Callable[[Any, str, datetime, datetime], Iterable[Any]] | None = None
    # record -> [(kind key, id)] of the parents an organization may override this kind's rules for, most specific
    # first (an application → its form). The record itself always counts as its own scope.
    scopes: Callable[[Any], Sequence[tuple[str, str]]] | None = None
    # The parent kinds `scopes` returns (validated when staff save an override for one of them).
    scope_kinds: tuple[str, ...] = ()
    # Who may see this kind's rows in the send log (with live titles and names) and override rules for one of its
    # records (e.g. "volunteers.view"). "" = nobody: required when `labels` or `names` is set (the registry checks).
    view_permission: str = ""
    # (charity, ids) -> {id: title} for the send log, read live.
    labels: Callable[[Any, list[str]], Mapping[str, str]] | None = None
    # (charity, recipient refs) -> {ref: display name} for the send log, read live ("user:<id>" refs are the
    # engine's own).
    names: Callable[[Any, list[str]], Mapping[str, str]] | None = None

    def id_of(self, record) -> str:
        return str(self.record_id(record) if self.record_id else record.pk)

    def charity_id_of(self, record):
        return self.charity_id(record) if self.charity_id else record.charity_id

    def anchor(self, key: str) -> Anchor | None:
        return next((anchor for anchor in self.anchors if anchor.key == key), None)

    def audience(self, key: str) -> Audience | None:
        return next((audience for audience in self.audiences if audience.key == key), None)


@dataclass(frozen=True)
class Template:
    """One language's text. `{placeholder}`s only; plain text (no HTML); paragraphs split on blank lines."""

    subject: str
    body: str


@dataclass(frozen=True)
class LinkButton:
    """A button under the text, pointing at a link the record kind supplies (`RecordKind.links`)."""

    key: str
    label: Mapping[str, str]  # per language: tr, en, ar
    primary: bool = True


@dataclass(frozen=True)
class Deadline:
    """The latest useful moment of a send: anchor + offset (a reminder is pointless once the day has passed)."""

    anchor: str
    offset_minutes: int = 0


@dataclass(frozen=True)
class RuleSpec:
    key: str  # "<app>.<what>", e.g. "orphans.visit_due"
    record_kind: str
    label_key: str
    audience: str
    category: str
    templates: Mapping[str, Template]  # tr, en and ar
    trigger: str = OFFSET
    description_key: str = ""
    # Offset rules: anchor key + signed default offset in minutes (-4320 = 3 days before) and the range the
    # organization may choose from.
    anchor: str = ""
    offset_minutes: int = 0
    min_offset_minutes: int = 0
    max_offset_minutes: int = 0
    default_enabled: bool = True
    # Channels the rule may use (e-mail always) and those on by default.
    channels: tuple[str, ...] = (EMAIL,)
    default_channels: tuple[str, ...] = (EMAIL,)
    # None = by category (reminders wait out quiet hours, transactional ones never do).
    quiet_hours: bool | None = None
    latest: Deadline | None = None
    # A send waiting out quiet hours or the daily cap never goes later than this after it first became due.
    max_delay_minutes: int = 24 * 60
    # Offset rules: after downtime, sends that became due up to this long ago are still sent.
    catch_up_minutes: int = 6 * 60
    links: tuple[LinkButton, ...] = ()
    # (record, recipient, locale) -> attachments (`Attachment(filename, content_type, content)`), made at send time.
    attachments: Callable[[Any, Recipient, str], Sequence[Attachment]] | None = None
    # Show the record kind's detail lines under the text.
    details: bool = True
    # Immediate rules fired again for a new change (documents asked for twice): each fire names its `occurrence`.
    repeatable: bool = False

    @property
    def is_offset(self) -> bool:
        return self.trigger == OFFSET

    @property
    def waits_out_quiet_hours(self) -> bool:
        return self.category != TRANSACTIONAL if self.quiet_hours is None else self.quiet_hours
