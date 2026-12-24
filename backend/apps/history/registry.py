"""Which records keep a change history, where they belong, and what may be undone.

`root` is the relation path to the record a change is shown under (a document → its volunteer), so a volunteer's history
lists the documents too. Records of what somebody said or signed (an assessment, a survey response, an application, a
consent) are history-only: they are corrected with a new entry, never by silently restoring old values.

Child files are not here on purpose: they keep their own access log and version history (`apps.orphans`), and nothing of
them may be read or undone through the general history.

`check_registry` runs at start-up and refuses a model, path or field that does not exist. A misspelled sensitive field
would otherwise put personal data into the history without a word.
"""

from dataclasses import dataclass, field
from functools import cache

from django.apps import apps
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured

from apps.assessments.sensitive import HISTORY_EXCLUDED as ASSESSMENT_HISTORY_EXCLUDED
from apps.assessments.sensitive import MEMBER_SENSITIVE_FIELDS as ASSESSMENT_MEMBER_FIELDS
from apps.beneficiaries.sensitive import BENEFICIARY_FIELDS, HOUSEHOLD_FIELDS
from apps.volunteers.sensitive import VOLUNTEER_SENSITIVE_FIELDS

# Never a meaningful change on their own.
ALWAYS_IGNORED = frozenset({"updated_at", "last_seen_at"})
# Logged only together with a real change (dragging rows around is not history).
QUIET = frozenset({"sort_order"})
LABEL_FIELDS = (
    "title",
    "name",
    "label",
    "display_name",
    "head_name",
    "subject",
    "description",
    "code",
    "key",
    "email",
    "reference_code",
    "rule_key",
    "type",
)

# Models an undo may never write, tracked or not: they change only through their own services.
NO_GENERIC_WRITE = frozenset(
    {
        # The proof that data was deleted.
        "destruction.DestructionRecord",
        # Not tracked: the history must not keep a second copy of what people wrote.
        "tasks.TaskComment",
    }
)


def generic_write_allowed(label: str) -> bool:
    return label not in NO_GENERIC_WRITE


@dataclass(frozen=True)
class Tracked:
    model: str
    module: str
    root: str | None = None
    revertable: bool = True
    # A hard-deleted row can't come back (a file's bytes are gone with it).
    restorable: bool = True
    # Never stored: the history says that they changed, not to what.
    sensitive: tuple[str, ...] = ()
    # Stored, because the child shield (`apps.orphans.shield.history_hidden_q`) and an undo need it, but shown to no
    # reader: like a sensitive field, the history says only that it changed.
    withheld: tuple[str, ...] = ()
    charity_path: str | None = None
    quiet: frozenset = field(default_factory=frozenset)
    # Changed only by their own route, with its rules: an update of one of them is not undone from here.
    own_route: frozenset = field(default_factory=frozenset)

    @property
    def model_class(self):
        return apps.get_model(self.model)

    def charity_lookup(self) -> str:
        if self.charity_path:
            return self.charity_path
        if any(f.name == "charity" for f in self.model_class._meta.concrete_fields):
            return "charity"
        return f"{self.root}__charity"


def _children(module: str, root: str, *models: str, **options) -> list[Tracked]:
    return [Tracked(model, module, root=root, **options) for model in models]


def _own(module: str, *models: str, **options) -> list[Tracked]:
    return [Tracked(model, module, **options) for model in models]


TRACKED: tuple[Tracked, ...] = (
    Tracked("tenants.Charity", "settings", charity_path="id"),
    *_own("settings", "tenants.CharityProfile", "currencies.Currency"),
    # The date of birth is left out because history readers need only `volunteers.view`, while the date itself is shown
    # to fewer people (apps.volunteers.sensitive.SensitiveView). Its verification is left out so that an undo never
    # verifies a date again.
    # The status is one of them: "risk" reads "inactive" without `volunteers.view_risk`. A change of the status alone is
    # not written down at all, because "the status changed" beside an unchanged "inactive" would say the same.
    Tracked(
        "volunteers.Volunteer",
        "volunteers",
        # Gender too: it is erased from a turned-down applicant's record and must not outlive it here.
        sensitive=(
            *VOLUNTEER_SENSITIVE_FIELDS,
            "date_of_birth",
            "dob_verified_at",
            "dob_verified_by",
            "gender",
            "status",
            "leaved_reason",
        ),
        quiet=frozenset({"status"}),
        own_route=frozenset({"status"}),
    ),
    Tracked("volunteers.VolunteerRole", "volunteers"),
    *_children(
        "volunteers",
        "volunteer",
        "volunteers.VolunteerSkill",
        "volunteers.VolunteerLanguage",
        "volunteers.VolunteerAvailabilitySlot",
    ),
    Tracked("volunteers.VolunteerCertification", "volunteers", root="volunteer", sensitive=("document",)),
    # A document is its file: once deleted, nothing to restore.
    Tracked("volunteers.VolunteerDocument", "volunteers", root="volunteer", restorable=False, sensitive=("file",)),
    Tracked("volunteers.VolunteerReference", "volunteers", root="volunteer", sensitive=("phone", "email", "notes")),
    Tracked("teams.Team", "volunteers"),
    *_children("volunteers", "team", "teams.TeamMembership", "teams.VolunteerTeamMembership"),
    *_own("tasks", "tasks.TaskBoard", "tasks.TaskLabel", "tasks.Task"),
    *_children("tasks", "board", "tasks.TaskSection", "tasks.TaskCustomField"),
    *_children("tasks", "task", "tasks.TaskAssignment", "tasks.TaskDependency", "tasks.TaskAttachment"),
    Tracked("beneficiaries.Beneficiary", "beneficiaries", sensitive=(*BENEFICIARY_FIELDS, "leaved_reason")),
    Tracked("beneficiaries.BeneficiaryHousehold", "beneficiaries", sensitive=HOUSEHOLD_FIELDS),
    Tracked("beneficiaries.Distribution", "beneficiaries", root="beneficiary", sensitive=("signature",)),
    Tracked(
        "beneficiaries.BeneficiaryFeedback",
        "beneficiaries",
        sensitive=("contact_name", "contact_phone", "category", "subject", "message", "resolution"),
        # Whom a complaint is about is for the people who handle complaints.
        withheld=("beneficiary", "household"),
        # An undo that took the mark off would show the complaint's text to everyone who sees the list.
        own_route=frozenset({"is_sensitive"}),
    ),
    # Case notes are sensitive as a whole.
    Tracked("beneficiaries.BeneficiaryNote", "beneficiaries", root="beneficiary", sensitive=("note",)),
    # The round's code counter only moves forward: an undo never hands out a used code again.
    Tracked("assessments.AssessmentRound", "beneficiaries", quiet=frozenset({"last_number"})),
    # An assessment is append-only (a correction is a new version), so its rows are history-only and keep no sensitive
    # or special-category value.
    Tracked(
        "assessments.HouseholdAssessment",
        "beneficiaries",
        root="household",
        revertable=False,
        restorable=False,
        sensitive=ASSESSMENT_HISTORY_EXCLUDED,
    ),
    Tracked(
        "assessments.AssessmentMember",
        "beneficiaries",
        root="assessment__household",
        revertable=False,
        restorable=False,
        # Who the row was linked to may be a child whose file the reader may not see.
        sensitive=(*ASSESSMENT_MEMBER_FIELDS, "beneficiary", "former_id", "match_status", "candidate_ids", "needs"),
    ),
    Tracked("files.FileFolder", "files"),
    Tracked("files.CharityFile", "files", restorable=False),
    Tracked("applications.ApplicationForm", "applications"),
    Tracked("applications.ApplicationFormField", "applications", root="form"),
    # What applicants typed (and the abuse-handling hashes) never goes into history; a decision is undone on the record
    # itself, so the application's own changes are history-only.
    Tracked(
        "applications.ApplicationSubmission",
        "applications",
        revertable=False,
        sensitive=(
            "answers",
            "files",
            "consent_text",
            "contact_phone_hash",
            "contact_email_hash",
            "ip_hash",
            "user_agent",
            "missing_documents",
            "review_note",
        ),
    ),
    # Settings and collectors are undoable; a version's questions are logged as "changed" only (a large JSON, never
    # restored over answers given to it); responses are history-only and keep no answers.
    Tracked("surveys.Survey", "surveys", sensitive=("public_token",)),
    Tracked("surveys.SurveyCollector", "surveys", root="survey"),
    Tracked("surveys.SurveyVersion", "surveys", root="survey", revertable=False, sensitive=("definition",)),
    Tracked(
        "surveys.SurveyResponse",
        "surveys",
        root="survey",
        revertable=False,
        sensitive=(
            "answers",
            "sensitive_answers",
            "consent_text",
            "respondent_key_hash",
            "ip_hash",
            "user_agent",
            "latitude",
            "longitude",
            "location_label",
        ),
    ),
    Tracked(
        "surveys.SurveyMedia",
        "surveys",
        root="survey",
        revertable=False,
        restorable=False,
        sensitive=("file", "uploaded_by"),
    ),
    # An organization's rule changes and settings are undoable; the send log is written by the engine and is no history.
    *_own("autonotify", "autonotify.AutoNotifyRule", "autonotify.AutoNotifySettings"),
)

_BY_LABEL = {spec.model: spec for spec in TRACKED}


def _follow(model, path: str):
    """The field at the end of a relation path ("assessment__household__charity")."""
    *relations, last = path.split("__")
    for part in relations:
        model = model._meta.get_field(part).related_model
    return model._meta.get_field(last)


def check_registry() -> None:
    """Refuse to start with an entry that names a model, path or field that does not exist."""
    if len(_BY_LABEL) != len(TRACKED):
        raise ImproperlyConfigured("history: a model is listed twice in TRACKED")
    for label in NO_GENERIC_WRITE:
        if label in _BY_LABEL:
            raise ImproperlyConfigured(f"history: {label} is in NO_GENERIC_WRITE and must not be tracked")
        _model(label)
    for spec in TRACKED:
        model = _model(spec.model)
        if model._meta.label != spec.model:
            raise ImproperlyConfigured(f"history: write {spec.model} as {model._meta.label}")
        paths = [
            *spec.sensitive,
            *spec.withheld,
            *spec.quiet,
            *spec.own_route,
            spec.charity_lookup(),
            *([spec.root] if spec.root else []),
        ]
        for path in paths:
            try:
                _follow(model, path)
            except FieldDoesNotExist as error:
                raise ImproperlyConfigured(f"history: {spec.model} has no field {path!r}") from error


def _model(label: str):
    try:
        return apps.get_model(label)
    except LookupError as error:
        raise ImproperlyConfigured(f"history: unknown model {label}") from error


def spec_for_label(label: str) -> Tracked | None:
    return _BY_LABEL.get(label)


@cache
def spec_for(model) -> Tracked | None:
    return _BY_LABEL.get(model._meta.label)


def tracked_models() -> list:
    return [spec.model_class for spec in TRACKED]


def root_model_label(spec: Tracked) -> str:
    """The model a change is filed under ("volunteers.Volunteer" for one of their documents)."""
    if not spec.root:
        return spec.model_class._meta.label
    return _follow(spec.model_class, spec.root).related_model._meta.label


@cache
def label_lookups(model) -> tuple[str, ...]:
    """Fields that name a record of `model` in the history list. The name is stored and searched, so a field the
    history must not keep never becomes one."""
    spec = spec_for(model)
    names = {f.name for f in model._meta.concrete_fields} - set(spec.sensitive if spec else ())
    if {"first_name", "last_name"} <= names:
        return ("first_name", "last_name")
    for candidate in LABEL_FIELDS:
        if candidate in names:
            return (candidate,)
    return ()


def record_label(instance) -> str:
    deferred = instance.get_deferred_fields()
    names = [name for name in label_lookups(type(instance)) if name not in deferred]
    return label_text(getattr(instance, name, "") for name in names)


def label_text(parts) -> str:
    """The parts of a record's name as one line. A text kept in several languages ({"en": …, "tr": …}, a survey's
    title) gives its English version, else the first one that is written."""
    words = []
    for part in parts:
        if isinstance(part, dict):
            part = part.get("en") or next((text for _, text in sorted(part.items()) if text), "")
        if part:
            words.append(str(part))
    return " ".join(words).strip()[:255]
