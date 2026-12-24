"""Spreadsheet rows → volunteer drafts: cleaned values, errors, warnings, duplicates.

Shared by the preview and the commit, so what the commit does is exactly what
the preview showed. Errors stop a row; warnings mean a value was dropped or kept
as typed. Each draft carries the action it gets under every duplicate mode, so
the screen can switch modes without another upload.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from pydantic import ValidationError

from api.table_import import values as clean
from api.table_import.mapping import columns_of
from apps.volunteers import minors
from apps.volunteers.models import Volunteer

from . import import_fields as spec
from .schemas import LanguageCreate, SkillCreate, VolunteerCreate

ON_DUPLICATE = ("skip", "update_empty", "create_anyway")

TEXT_FIELDS = {
    "nationality": "nationality",
    "city": "city",
    "state": "state",
    "address": "address_line1",
    "postcode": "postcode",
    "country": "country",
    "emergency_contact_name": "emergency_contact_name",
    "motivation": "motivation",
    "previous_experience": "previous_experience",
}
CHOICE_FIELDS = {
    "gender": ("gender", spec.GENDERS, "gender_unknown"),
    "availability": ("availability_frequency", spec.AVAILABILITY, "availability_unknown"),
    "volunteer_type": ("volunteer_type", spec.VOLUNTEER_TYPES, "type_unknown"),
}
# Model field → import field key, for schema errors.
MODEL_TO_KEY = {
    **{model: key for key, model in TEXT_FIELDS.items()},
    **{model: key for key, (model, _, _) in CHOICE_FIELDS.items()},
    "first_name": "first_name",
    "last_name": "last_name",
    "email": "email",
    "phone": "phone",
    "date_of_birth": "date_of_birth",
    "national_id_number": "national_id_number",
    "notes_internal": "notes",
    "emergency_contact_phone": "emergency_contact_phone",
    "interests": "interests",
    "hours_per_week_min": "hours_per_week",
    "hours_per_week_max": "hours_per_week",
}
_LEVEL_IN_BRACKETS = re.compile(r"^(.*?)\s*[(\[]\s*([^)\]]+?)\s*[)\]]\s*$")
_LEVEL_AFTER_DASH = re.compile(r"^(.*?)\s*(?:\s[-–]\s|:)\s*(.+)$")
_MAX_HOURS = 168


@dataclass
class RowDraft:
    row: int
    data: dict = field(default_factory=dict)  # VolunteerCreate input
    values: dict = field(default_factory=dict)  # what the preview shows, by import field key
    skills: list[dict] = field(default_factory=list)
    languages: list[dict] = field(default_factory=list)
    status: str | None = None
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    duplicate: dict | None = None
    actions: dict[str, str] = field(default_factory=dict)
    match_id: UUID | None = None  # existing volunteer this row updates
    restore_id: UUID | None = None  # deleted volunteer (same e-mail) this row brings back
    # A date of birth under 18: blocking unless the row matches a record already holding that date.
    under_minimum_age: date | None = None

    def problem(self, key: str, code: str, *, blocking: bool) -> None:
        (self.errors if blocking else self.warnings).append({"field": key, "code": code})

    @property
    def phone_key(self) -> str:
        digits = clean.phone_digits(self.data.get("phone", ""))
        return digits if len(digits) >= 7 else ""

    @property
    def national_id(self) -> str:
        return re.sub(r"\s", "", self.data.get("national_id_number", ""))


class _Row:
    """Reads one sheet row through the mapping."""

    def __init__(self, cells: list[str], columns: dict[str, list[int]]):
        self.cells = cells
        self.columns = columns

    def one(self, key: str) -> str:
        indexes = self.columns.get(key)
        return self.cells[indexes[0]].strip() if indexes else ""

    def all(self, key: str) -> list[str]:
        return [self.cells[i].strip() for i in self.columns.get(key, []) if self.cells[i].strip()]


def _names(draft: RowDraft, row: _Row) -> None:
    first, last, full = (
        clean.tidy_name(row.one("first_name")),
        clean.tidy_name(row.one("last_name")),
        row.one("full_name"),
    )
    if full and not first and not last:
        first, last = clean.split_full_name(full)
        if len(full.split()) > 2 and "," not in full:
            draft.problem("full_name", "name_split", blocking=False)
    elif full and not first:
        first = clean.tidy_name(full)
    draft.values.update(first_name=first, last_name=last)
    if not first:
        draft.problem("first_name", "first_name_required", blocking=True)
    if not last:
        draft.problem("last_name", "last_name_required", blocking=True)
    draft.data.update(first_name=first, last_name=last)


def _email(draft: RowDraft, row: _Row) -> None:
    email = row.one("email").lower().removeprefix("mailto:").strip()
    draft.values["email"] = email
    if not email:
        draft.problem("email", "email_required", blocking=True)
    elif email == spec.TEMPLATE_EXAMPLE_EMAIL:
        draft.problem("email", "template_example", blocking=True)
    draft.data["email"] = email


def _phone(draft: RowDraft, row: _Row, key: str, model_field: str) -> None:
    raw = row.one(key)
    if not raw:
        return
    try:
        phone = clean.normalize_phone(raw)
    except ValueError:
        phone = raw[:50]
        draft.problem(key, "phone_unrecognised", blocking=False)
    draft.values[key] = phone
    draft.data[model_field] = phone


def _birth_date(draft: RowDraft, row: _Row, today: date) -> None:
    raw = row.one("date_of_birth")
    try:
        born = clean.parse_date(raw, today=today)
    except ValueError:
        draft.problem("date_of_birth", "date_invalid", blocking=False)
        return
    if born is None:
        return
    if born > today:
        draft.problem("date_of_birth", "date_in_future", blocking=False)
    elif born.year < 1900:
        draft.problem("date_of_birth", "date_too_old", blocking=False)
    elif minors.is_under_minimum_age(born, today):
        # No volunteers under 18. Decided once the row is matched (`mark_duplicates`): a new
        # record, a restored one or a changed date is refused; a record already holding this date is updated.
        draft.values["date_of_birth"] = born.isoformat()
        draft.under_minimum_age = born
    else:
        draft.values["date_of_birth"] = born.isoformat()
        draft.data["date_of_birth"] = born


def _choices(draft: RowDraft, row: _Row) -> None:
    for key, (model_field, lookup, code) in CHOICE_FIELDS.items():
        try:
            value = clean.match_choice(row.one(key), lookup)
        except ValueError:
            draft.problem(key, code, blocking=False)
            continue
        if value:
            draft.values[key] = value
            draft.data[model_field] = value
    try:
        draft.status = clean.match_choice(row.one("status"), spec.STATUSES)
    except ValueError:
        draft.problem("status", "status_unknown", blocking=False)
    if draft.status:
        draft.values["status"] = draft.status


def _texts(draft: RowDraft, row: _Row) -> None:
    for key, model_field in TEXT_FIELDS.items():
        if value := row.one(key):
            draft.values[key] = value
            draft.data[model_field] = value
    national_id = re.sub(r"\s", "", row.one("national_id_number"))
    if national_id:
        if len(national_id) == 11 and national_id.isdigit() and not clean.is_valid_tc_kimlik(national_id):
            draft.problem("national_id_number", "national_id_checksum", blocking=False)
        draft.values["national_id_number"] = national_id
        draft.data["national_id_number"] = national_id
    if notes := "\n".join(row.all("notes")):
        draft.values["notes"] = notes
        draft.data["notes_internal"] = notes


def _leveled(text: str, levels: dict[str, str]) -> tuple[str, str | None]:
    """ "First aid (expert)" / "Arabic - native" → (name, level); an unknown tail stays in the name."""
    for pattern in (_LEVEL_IN_BRACKETS, _LEVEL_AFTER_DASH):
        if (match := pattern.match(text)) and clean.fold_key(match.group(2)) in levels:
            return match.group(1).strip(), levels[clean.fold_key(match.group(2))]
    return text, None


def _lists(draft: RowDraft, row: _Row) -> None:
    # The preview shows a level only when the sheet gave one; the record gets the schema default otherwise.
    shown_skills, shown_languages = [], []
    for text in (item for cell in row.all("skills") for item in clean.split_list(cell)):
        name, level = _leveled(text, spec.SKILL_LEVELS)
        draft.skills.append(SkillCreate(name=name[:150], proficiency=level or "beginner").model_dump())
        shown_skills.append({"name": name[:150], "level": level})
    for text in (item for cell in row.all("languages") for item in clean.split_list(cell)):
        name, level = _leveled(text, spec.LANGUAGE_LEVELS)
        draft.languages.append(LanguageCreate(language=name[:100], proficiency=level or "conversational").model_dump())
        shown_languages.append({"name": name[:100], "level": level})
    interests = [item for cell in row.all("interests") for item in clean.split_list(cell)]
    if shown_skills:
        draft.values["skills"] = shown_skills
    if shown_languages:
        draft.values["languages"] = shown_languages
    if interests:
        draft.values["interests"] = interests
        draft.data["interests"] = interests


def _engagement(draft: RowDraft, row: _Row) -> None:
    try:
        hours = clean.parse_range(row.one("hours_per_week"))
    except ValueError:
        hours = None
        draft.problem("hours_per_week", "hours_invalid", blocking=False)
    if hours and hours[1] > _MAX_HOURS:
        draft.problem("hours_per_week", "hours_invalid", blocking=False)
    elif hours:
        draft.values["hours_per_week"] = f"{hours[0]}-{hours[1]}" if hours[0] != hours[1] else str(hours[0])
        draft.data.update(hours_per_week_min=hours[0], hours_per_week_max=hours[1])
    try:
        consent = clean.parse_bool(row.one("consent_data"))
    except ValueError:
        consent = None
        draft.problem("consent_data", "consent_unknown", blocking=False)
    if consent is not None:
        draft.values["consent_data"] = consent
        draft.data["agreed_data_privacy"] = consent


def _schema_errors(draft: RowDraft) -> None:
    try:
        VolunteerCreate.model_validate(draft.data)
    except ValidationError as exc:
        for error in exc.errors():
            model_field = str(error["loc"][0]) if error["loc"] else ""
            key = MODEL_TO_KEY.get(model_field, model_field)
            code = (
                "email_invalid"
                if model_field == "email"
                else ("too_long" if error["type"] == "string_too_long" else "invalid")
            )
            already = any(e["field"] == key for e in draft.errors)
            if not already:
                draft.problem(key, code, blocking=True)


def draft_row(number: int, cells: list[str], mapping: list[str | None], today: date) -> RowDraft:
    draft = RowDraft(row=number)
    row = _Row(cells, columns_of(mapping))
    _names(draft, row)
    _email(draft, row)
    _phone(draft, row, "phone", "phone")
    _phone(draft, row, "emergency_contact_phone", "emergency_contact_phone")
    _birth_date(draft, row, today)
    _choices(draft, row)
    _texts(draft, row)
    _lists(draft, row)
    _engagement(draft, row)
    if not draft.errors:
        _schema_errors(draft)
    return draft


# ── duplicates ──


@dataclass
class ExistingVolunteers:
    by_email: dict[str, dict] = field(default_factory=dict)
    deleted_by_email: dict[str, UUID] = field(default_factory=dict)
    by_phone: dict[str, dict] = field(default_factory=dict)
    by_national_id: dict[str, dict] = field(default_factory=dict)
    # Stored dates of birth by volunteer id, for the age rule only (never shown in the preview).
    births: dict[UUID, date] = field(default_factory=dict)


def existing_volunteers(charity_id) -> ExistingVolunteers:
    index = ExistingVolunteers()
    rows = Volunteer.objects.filter(charity_id=charity_id).values(
        "id", "code", "first_name", "last_name", "email", "phone", "national_id_number", "is_deleted", "date_of_birth"
    )
    for row in rows:
        email = (row["email"] or "").lower()
        if row["is_deleted"]:
            index.deleted_by_email.setdefault(email, row["id"])
            continue
        if row["date_of_birth"]:
            index.births[row["id"]] = row["date_of_birth"]
        person = {"id": row["id"], "code": row["code"], "name": f"{row['first_name']} {row['last_name']}".strip()}
        index.by_email.setdefault(email, person)
        if len(digits := clean.phone_digits(row["phone"])) >= 7:
            index.by_phone.setdefault(digits, person)
        if national_id := re.sub(r"\s", "", row["national_id_number"] or ""):
            index.by_national_id.setdefault(national_id, person)
    return index


def _existing_match(draft: RowDraft, index: ExistingVolunteers) -> tuple[list[str], dict | None]:
    found = [
        ("email", index.by_email.get(draft.data["email"])),
        ("national_id", index.by_national_id.get(draft.national_id) if draft.national_id else None),
        ("phone", index.by_phone.get(draft.phone_key) if draft.phone_key else None),
    ]
    by = [kind for kind, person in found if person]
    return by, next((person for _, person in found if person), None)


def _file_match(draft: RowDraft, seen: dict[tuple[str, str], int]) -> tuple[list[str], int | None]:
    keys = [("email", draft.data["email"]), ("national_id", draft.national_id), ("phone", draft.phone_key)]
    hits = [(kind, seen[(kind, value)]) for kind, value in keys if value and (kind, value) in seen]
    return [kind for kind, _ in hits], (hits[0][1] if hits else None)


def _remember(draft: RowDraft, seen: dict[tuple[str, str], int]) -> None:
    for kind, value in (("email", draft.data["email"]), ("national_id", draft.national_id), ("phone", draft.phone_key)):
        if value:
            seen.setdefault((kind, value), draft.row)


def _set_actions(draft: RowDraft, *, existing_by: list[str], file_by: list[str]) -> None:
    new = "restore" if draft.restore_id else "create"
    if draft.errors:
        draft.actions = dict.fromkeys(ON_DUPLICATE, "error")
    elif existing_by:
        # The e-mail is unique per charity, so an e-mail match can't become a second record.
        draft.actions = {
            "skip": "skip",
            "update_empty": "update",
            "create_anyway": "skip" if "email" in existing_by else new,
        }
    elif file_by:
        draft.actions = {"skip": "skip", "update_empty": "skip", "create_anyway": new}
    else:
        draft.actions = dict.fromkeys(ON_DUPLICATE, new)


def mark_duplicates(drafts: list[RowDraft], index: ExistingVolunteers) -> None:
    seen: dict[tuple[str, str], int] = {}
    for draft in drafts:
        existing_by, person, file_by, first_row = [], None, [], None
        if not draft.errors:
            existing_by, person = _existing_match(draft, index)
            file_by, first_row = _file_match(draft, seen)
            if "email" in file_by:
                draft.problem("email", "email_duplicate_in_file", blocking=True)
            if "email" not in existing_by:
                draft.restore_id = index.deleted_by_email.get(draft.data["email"])
        if existing_by:
            draft.match_id = person["id"]
            draft.duplicate = {"source": "existing", "by": existing_by, "volunteer": person, "row": None}
        elif file_by:
            draft.duplicate = {"source": "file", "by": file_by, "volunteer": None, "row": first_row}
        unchanged_minor = _age_rule(draft, index, existing_by)
        _set_actions(draft, existing_by=existing_by, file_by=file_by)
        if unchanged_minor:
            # The matched record keeps its date; a second record under 18 is never made.
            draft.actions = {key: "skip" if action in ("create", "restore") else action
                             for key, action in draft.actions.items()}  # fmt: skip
        if not draft.errors:
            _remember(draft, seen)


def _age_rule(draft: RowDraft, index: ExistingVolunteers, existing_by: list[str]) -> bool:
    """A row whose date is under 18: blocking for a new or restored record or a changed date; a row matching a
    record that already holds this date (staff verified it) only warns, so its other fields still
    update. → True in that case."""
    born = draft.under_minimum_age
    if born is None:
        return False
    if not draft.errors and existing_by and index.births.get(draft.match_id) == born:
        draft.problem("date_of_birth", "under_minimum_age", blocking=False)
        return True
    draft.problem("date_of_birth", "under_minimum_age", blocking=True)
    return False
