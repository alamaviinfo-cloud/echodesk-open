"""Children and their orphan files from a spreadsheet: template, preview, commit (dry run or for real), rollback.

The preview never writes. The commit re-reads the same file with the mapping the person confirmed, checks every row
again and writes row by row through `files.create_file` (the same rules as the screen: codes, duplicate guard,
classes) inside one transaction; a dry run rolls that transaction back and answers what would have happened. A real
commit is an `OrphanImport` batch: rolling it back deletes the files, the children and the households it made,
refused once anything was recorded on them after the import (documents, consents, images, edits; case notes,
aid records and other work on the children in the beneficiaries module).

Rows sharing a household code are siblings: the first row opens the household, the others join it. A household code
that is an existing household's code (`H-2026-0001`) attaches the child to that household. Duplicates (same ID
number, or same household + birth date + similar name, or a legacy code already in use, or twice in the file) are
skipped unless the person chose to import them anyway. Missing documents and consents land on the open-items list.
Identity values come in only from `orphans.identity` holders; for anyone else each one is a row error.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from django.db import DatabaseError, router, transaction
from django.db.models import ProtectedError, RestrictedError
from django.db.models.deletion import Collector
from django.utils import timezone
from fastapi import HTTPException

from api.table_import import reader
from api.table_import.mapping import columns_of, resolve_mapping
from api.table_import.preview import columns_out
from api.table_import.template import build_template
from api.table_import.values import (
    match_choice,
    normalize_phone,
    parse_bool,
    parse_date,
    split_full_name,
    tidy_name,
)
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.common.text import fold_ascii
from apps.history import context as change_context
from apps.orphans import choices as c
from apps.orphans import classify, codes, duplicates, shield, workflow
from apps.orphans import custom_fields as cf
from apps.orphans.models import (
    OrphanCareChange,
    OrphanChange,
    OrphanConsent,
    OrphanDecision,
    OrphanDocument,
    OrphanFile,
    OrphanGoal,
    OrphanHouseholdValues,
    OrphanIdentity,
    OrphanImport,
    OrphanMedia,
    OrphanTask,
    OrphanVisit,
    OrphanWellbeing,
)

from . import files
from . import import_fields as spec
from .access import OrphanAccess
from .common import charity_today

# Neutral on purpose: generic-history readers must not learn that these children are orphans.
HISTORY_LABEL = "table_import"


@dataclass
class RowDraft:
    row: int
    values: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    duplicate: dict | None = None
    household_key: str = ""
    existing_household_id: object = None
    # A child of an existing household who has no file yet: the file is opened for them.
    match_beneficiary_id: object = None
    # Update mode: the existing file this row names (by system file number or legacy code), and how it was found.
    match_file_id: object = None
    match_by: str = ""
    # What a row must have to open a new file (a name, a household): errors only when the row is not an update.
    create_errors: list = field(default_factory=list)
    # Update mode: the import keys whose values differ from the file (the preview's "what will change").
    changes: list = field(default_factory=list)
    # Values the importer guessed (an unknown occupation taken as "other"): they fill an empty field, never replace one.
    guessed: set = field(default_factory=set)


@dataclass
class Plan:
    table: reader.Table
    mapping: list
    guessed: list
    drafts: list
    # The columns of this organization (fixed + its own fields) and the sensitive ones among them.
    fields: tuple = ()
    sensitive: frozenset = frozenset()
    labels: dict = field(default_factory=dict)


def _cell(cells: list[str], columns: dict, key: str) -> str:
    return " ".join(cells[i] for i in columns.get(key, []) if cells[i]).strip()


def _choice(draft: RowDraft, key: str, text: str, lookup: dict) -> None:
    try:
        value = match_choice(text, lookup)
    except ValueError:
        draft.errors.append({"field": key, "code": "invalid_choice"})
        return
    if value:
        draft.values[key] = value


def _date(draft: RowDraft, key: str, text: str, today: date) -> None:
    try:
        value = parse_date(text, today=today)
    except ValueError:
        draft.errors.append({"field": key, "code": "invalid_date"})
        return
    if value and value > today:
        draft.errors.append({"field": key, "code": "future_date"})
    elif value:
        draft.values[key] = value


def _bool(draft: RowDraft, key: str, text: str) -> None:
    try:
        value = parse_bool(text)
    except ValueError:
        draft.errors.append({"field": key, "code": "invalid_bool"})
        return
    if value is not None:
        draft.values[key] = value


CHOICES = {
    "gender": spec.GENDERS,
    "father_status": spec.PARENT_STATUSES,
    "mother_status": spec.PARENT_STATUSES,
    "father_cause": spec.CAUSES,
    "mother_cause": spec.CAUSES,
    "lives_with": spec.LIVES_WITH,
    "legal_representative": spec.LEGAL_REPRESENTATIVES,
    "school_type": spec.SCHOOL_TYPES,
    "status": spec.PROGRAM_STATUSES,
}
DATES = ("date_of_birth", "intake_date")
# A parent's date may be a bare year ("2015"): kept as the year (`father_status_year`), never a made-up 1 January.
PARENT_DATES = {"father_date": "father", "mother_date": "mother"}
BOOLS = ("birth_date_estimated", "attends_school")
NAMES = ("household_head", "caregiver_name", "father_name", "mother_name")
TEXTS = (
    "file_number",
    "legacy_code",
    "household_ref",
    "district",
    "address",
    "notes",
    "source_partner",
    "source_period",
    "birthplace",
    "school_name",
    "community",
    "country",
    "city",
    "caregiver_relation",
    "grade",
    "id_number",
    "nationality",
    "name_native",
)


def _limit(model, name: str) -> int:
    return model._meta.get_field(name).max_length


# The column each text cell lands in. A longer value is a row error (`too_long`): never cut silently (a cut legacy code
# or ID number points at someone else) and never a database error at commit (PostgreSQL refuses an over-long varchar).
MAX_LENGTHS = {
    "first_name": _limit(Beneficiary, "first_name"),
    "last_name": _limit(Beneficiary, "last_name"),
    "household_head": _limit(BeneficiaryHousehold, "head_name"),
    "household_phone": _limit(BeneficiaryHousehold, "phone"),
    "community": min(_limit(BeneficiaryHousehold, "community"), _limit(Beneficiary, "community")),
    "country": _limit(BeneficiaryHousehold, "country"),
    "city": _limit(BeneficiaryHousehold, "city"),
    "district": _limit(BeneficiaryHousehold, "district"),
    "address": 2000,
    "notes": 5000,
    "file_number": _limit(OrphanFile, "file_number"),
    "father_name": _limit(OrphanFile, "father_name"),
    "mother_name": _limit(OrphanFile, "mother_name"),
    "source_partner": _limit(OrphanFile, "source_partner"),
    "source_period": _limit(OrphanFile, "source_period"),
    "birthplace": _limit(OrphanIdentity, "birthplace"),
    "school_name": _limit(OrphanIdentity, "school_name"),
    "legacy_code": _limit(OrphanFile, "legacy_code"),
    "household_ref": _limit(OrphanFile, "legacy_code"),
    "caregiver_name": _limit(OrphanFile, "caregiver_name"),
    "caregiver_relation": _limit(OrphanFile, "caregiver_relation"),
    "caregiver_phone": _limit(OrphanFile, "caregiver_phone"),
    "grade": _limit(OrphanFile, "grade"),
    "id_number": _limit(OrphanIdentity, "id_number"),
    "nationality": _limit(OrphanIdentity, "nationality"),
    "name_native": _limit(OrphanIdentity, "name_native"),
}
# Statuses a table may set: not_eligible and suspended need a reason code, which only the status route records.
STATUSES_NEEDING_REASON = ("not_eligible", "suspended")
IMPORTED = "imported"
FAMILY_SIZE_MAX = 99
_YEAR = re.compile(r"^\d{4}$")


def _check_lengths(draft: RowDraft) -> None:
    for key, limit in MAX_LENGTHS.items():
        value = draft.values.get(key)
        if not isinstance(value, str):
            continue
        stored = duplicates.normalize_id(value) if key == "id_number" else value
        if len(stored) > limit:
            draft.errors.append({"field": key, "code": "too_long"})
            draft.values.pop(key)


def household_key(ref: str) -> str:
    """Rows with the same household code are siblings: compared without case, accents, spaces and punctuation, but
    with the letters of every script ("أ-1" and "ب-1" are two households; an ASCII-only fold would make both "1")."""
    return "".join(ch for ch in fold_ascii(ref) if ch.isalnum())


def _parent_date(draft: RowDraft, key: str, text: str, today: date) -> None:
    """A full date, or a bare year (1900 … this year) kept as `<key>_year`."""
    value = " ".join(text.split())
    if _YEAR.match(value):
        year = int(value)
        if year > today.year:
            draft.errors.append({"field": key, "code": "future_date"})
        elif year < 1900:
            draft.errors.append({"field": key, "code": "invalid_date"})
        else:
            draft.values[f"{key}_year"] = year
        return
    _date(draft, key, value, today)


def _work(draft: RowDraft, text: str) -> None:
    """A caregiver's work as the list words it ("Terzi"): a known word is its choice, anything else is "other" with a
    warning — an occupation is never the reason a child is not imported."""
    try:
        value = match_choice(text, spec.WORK)
    except ValueError:
        value = c.Work.OTHER
        draft.guessed.add("caregiver_work")
        draft.warnings.append({"field": "caregiver_work", "code": "work_as_other"})
    if value:
        draft.values["caregiver_work"] = value


def _family_size(draft: RowDraft, text: str) -> None:
    if not text:
        return
    try:
        value = int(float(text.replace(",", ".")))
    except ValueError:
        value = 0
    if 1 <= value <= FAMILY_SIZE_MAX:
        draft.values["family_size"] = value
    else:
        draft.errors.append({"field": "family_size", "code": "invalid_number"})


def draft_row(number: int, cells: list[str], columns: dict, today: date) -> RowDraft:
    draft = RowDraft(row=number)
    first, last = _cell(cells, columns, "first_name"), _cell(cells, columns, "last_name")
    full = _cell(cells, columns, "full_name")
    if full and not (first and last):
        split_first, split_last = split_full_name(full)
        first, last = first or split_first, last or split_last
    if not first:
        draft.create_errors.append({"field": "first_name", "code": "required"})
    # Only what the row says: an empty cell never becomes an empty value (an update must not blank a name).
    for key, text in (("first_name", first), ("last_name", last)):
        if text:
            draft.values[key] = tidy_name(text)
    for key in NAMES:
        if text := _cell(cells, columns, key):
            draft.values[key] = tidy_name(text)
    for key in ("household_phone", "caregiver_phone"):
        if text := _cell(cells, columns, key):
            try:
                draft.values[key] = normalize_phone(text) or text
            except ValueError:  # an unreadable number is the row's error, not a 500 for the whole sheet
                draft.values[key] = text
                draft.errors.append({"field": key, "code": "invalid_phone"})
    for key in TEXTS:
        if text := _cell(cells, columns, key):
            draft.values[key] = text
    _check_lengths(draft)
    for key, lookup in CHOICES.items():
        _choice(draft, key, _cell(cells, columns, key), lookup)
    _work(draft, _cell(cells, columns, "caregiver_work"))
    _family_size(draft, _cell(cells, columns, "family_size"))
    for key in DATES:
        _date(draft, key, _cell(cells, columns, key), today)
    for key in PARENT_DATES:
        _parent_date(draft, key, _cell(cells, columns, key), today)
    for key in BOOLS:
        _bool(draft, key, _cell(cells, columns, key))
    if draft.values.get("status") in STATUSES_NEEDING_REASON:
        # Only a new file takes the status; an update never changes it (`_workflow_warnings`).
        draft.create_errors.append({"field": "status", "code": "status_needs_reason"})
    draft.household_key = household_key(draft.values.get("household_ref", ""))
    if not (draft.household_key or draft.values.get("household_head") or draft.values.get("caregiver_name")):
        draft.create_errors.append({"field": "household_ref", "code": "household_missing"})
    return draft


_ACCOUNT = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$")


def _holds_accounts(column: dict) -> bool:
    """A sheet column of IBANs, by its header or its cells: this import has no field for one, and the preview never
    echoes bank accounts back."""
    return "iban" in fold_ascii(column["header"]).casefold() or any(
        _ACCOUNT.match("".join(sample.split()).upper()) for sample in column["samples"]
    )


def _custom_cells(draft: RowDraft, cells: list[str], columns: dict, definitions: dict) -> None:
    """A mapped custom column's cell checked against its field (a row error per bad value)."""
    for key, definition in definitions.items():
        text = _cell(cells, columns, key)
        if not text:
            continue
        try:
            value = cf.clean(definition, text)
        except cf.CustomValueError as problem:
            draft.errors.append({"field": key, "code": problem.code})
            continue
        if value is not None:
            draft.values[key] = value


def _screen_identity(drafts: list[RowDraft], access: OrphanAccess, sensitive=spec.SENSITIVE_KEYS) -> None:
    """Without `orphans.identity` a row may not bring identity values: each one is a row error (`identity_forbidden`)
    and the value is dropped before anything reads it (the duplicate pass would otherwise search by the number). An
    identity column left empty is fine, so the template works for everyone."""
    if access.has("identity"):
        return
    for draft in drafts:
        for key in sorted(sensitive):
            if draft.values.pop(key, None) is not None:
                draft.errors.append({"field": key, "code": "identity_forbidden"})


def _attach_existing_households(charity_id, drafts: list[RowDraft]) -> None:
    refs = {d.values["household_ref"].strip().upper() for d in drafts if d.values.get("household_ref")}
    if not refs:
        return
    known = {
        code.upper(): pk
        for pk, code in BeneficiaryHousehold.objects.filter(charity_id=charity_id, code__in=refs).values_list(
            "id", "code"
        )
    }
    for draft in drafts:
        ref = draft.values.get("household_ref", "").strip().upper()
        if ref in known:
            draft.existing_household_id = known[ref]


def _legacy_key(code: str) -> str:
    """Case and spaces aside (punctuation kept: "Y-17" and "Y1-7" are two codes)."""
    return "".join(code.split()).casefold()


def _file_number_key(number: str) -> str:
    return "".join(number.split()).upper()


def _match_existing(charity_id, drafts: list[RowDraft], update: bool) -> None:
    """The existing file of this organization a row names: by the system file number (both modes: such a row never
    opens a new file), else — in update mode — by its legacy code. Another organization's files are never looked at."""
    wanted_numbers = {_file_number_key(d.values["file_number"]) for d in drafts if d.values.get("file_number")}
    by_number = {}
    if wanted_numbers:
        for pk, number in OrphanFile.objects.filter(charity_id=charity_id).values_list("id", "file_number"):
            if _file_number_key(number) in wanted_numbers:
                by_number[_file_number_key(number)] = pk
    by_legacy: dict = {}
    if update:
        legacy_rows = (
            OrphanFile.objects.filter(charity_id=charity_id).exclude(legacy_code="").values_list("id", "legacy_code")
        )
        for pk, code in legacy_rows:
            by_legacy.setdefault(_legacy_key(code), []).append(pk)
    for draft in drafts:
        v = draft.values
        number_match = None
        if v.get("file_number"):
            number_match = by_number.get(_file_number_key(v["file_number"]))
            if number_match is None:
                draft.errors.append({"field": "file_number", "code": "file_not_found"})
                continue
        legacy_matches = by_legacy.get(_legacy_key(v["legacy_code"]), []) if v.get("legacy_code") else []
        if number_match is not None:
            if legacy_matches and number_match not in legacy_matches:
                draft.errors.append({"field": "legacy_code", "code": "match_conflict"})
                continue
            draft.match_file_id, draft.match_by = number_match, "file_number"
        elif len(legacy_matches) > 1:
            draft.errors.append({"field": "legacy_code", "code": "legacy_code_ambiguous"})
        elif legacy_matches:
            draft.match_file_id, draft.match_by = legacy_matches[0], "legacy_code"


def _require_for_create(drafts: list[RowDraft], update: bool) -> None:
    """A row that opens a new file needs a name and a household; a row that updates one needs neither. In skip mode a
    row naming an existing file is not an update: it stays a duplicate and its own checks stand."""
    for draft in drafts:
        if not (update and draft.match_file_id):
            draft.errors += draft.create_errors


def _households_of_updated(charity_id, drafts: list[RowDraft]) -> None:
    """A household code of the sheet ("A-1") on an updated child is that child's household: a new sibling on another
    row with the same code joins it instead of opening a new one."""
    matched = {d.match_file_id for d in drafts if d.match_file_id and d.household_key and not d.existing_household_id}
    if not matched:
        return
    homes = dict(OrphanFile.objects.filter(charity_id=charity_id, id__in=matched).values_list("id", "household_id"))
    by_key: dict = {}
    for draft in drafts:
        if draft.match_file_id in homes and draft.household_key and not draft.existing_household_id:
            by_key.setdefault(draft.household_key, homes[draft.match_file_id])
    for draft in drafts:
        if not draft.match_file_id and not draft.existing_household_id and draft.household_key in by_key:
            draft.existing_household_id = by_key[draft.household_key]


def _mark_updates_twice(drafts: list[RowDraft]) -> None:
    """Two rows naming the same file: the first one updates it, the second is a duplicate in the file (never applied)."""
    seen: dict = {}
    for draft in drafts:
        if draft.errors or not draft.match_file_id:
            continue
        if draft.match_file_id in seen:
            draft.duplicate = {"source": "file", "row": seen[draft.match_file_id], "by": [draft.match_by]}
        else:
            seen[draft.match_file_id] = draft.row


def _mark_duplicates(charity_id, drafts: list[RowDraft], update: bool) -> None:
    legacy_taken = {
        _legacy_key(code)
        for code in OrphanFile.objects.filter(charity_id=charity_id)
        .exclude(legacy_code="")
        .values_list("legacy_code", flat=True)
    }
    seen: dict = {}
    people: dict = {}
    for draft in drafts:
        if draft.errors:
            continue
        if draft.match_file_id:
            if update:
                continue  # an update, not a new file: `_mark_updates_twice` watches it
            draft.duplicate = {"source": "existing", "by": [draft.match_by]}
            continue
        v = draft.values
        name = f"{v.get('first_name', '')} {v.get('last_name', '')}".strip()
        by = []
        if v.get("legacy_code") and _legacy_key(v["legacy_code"]) in legacy_taken:
            by.append("legacy_code")
        found = duplicates.find(
            charity_id,
            id_number=v.get("id_number", ""),
            household_id=draft.existing_household_id,
            birth_date=v.get("date_of_birth"),
            full_name=name,
        )
        by += [reason for candidate in found if candidate.orphan_id for reason in candidate.by]
        without_file = [candidate for candidate in found if not candidate.orphan_id]
        if not by and len(without_file) == 1:
            draft.match_beneficiary_id = without_file[0].beneficiary_id
            draft.warnings.append({"field": "first_name", "code": "existing_child"})
        if by:
            draft.duplicate = {"source": "existing", "by": sorted(set(by))}
            continue
        _mark_in_file(draft, seen, people)


def _mark_in_file(draft: RowDraft, seen: dict, people: dict) -> None:
    """Twice in the same file: the same ID number or legacy code, or the same household + birth date + a similar
    name — the same rule `files.create_file` applies at commit against the rows already written, so a pair it would
    refuse (twins with similar names) shows here and `on_duplicate` decides, instead of failing at commit."""
    v = draft.values
    keys = []
    if v.get("id_number"):
        keys.append(("id_number", duplicates.normalize_id(v["id_number"])))
    if v.get("legacy_code"):
        keys.append(("legacy_code", _legacy_key(v["legacy_code"])))
    found = next(((key[0], seen[key]) for key in keys if key in seen), None)
    home = draft.existing_household_id or draft.household_key
    name = f"{v.get('first_name', '')} {v.get('last_name', '')}".strip()
    family = (home, v.get("date_of_birth")) if home and v.get("date_of_birth") else None
    if found is None and family is not None:
        found = next(
            (("name", row) for row, other in people.get(family, []) if duplicates.similar_names(name, other)), None
        )
    if found is not None:
        draft.duplicate = {"source": "file", "row": found[1], "by": [found[0]]}
    for key in keys:
        seen.setdefault(key, draft.row)
    if family is not None:
        people.setdefault(family, []).append((draft.row, name))


def build_plan(
    charity,
    access: OrphanAccess,
    content: bytes,
    filename: str,
    mapping: list | None,
    update: bool = False,
) -> Plan:
    table = reader.read_table(content, filename)
    fields = spec.fields_for(charity.id)
    sensitive = spec.sensitive_keys(fields)
    chosen, guessed = resolve_mapping(mapping, table.header, fields)
    columns = columns_of(chosen)
    today = charity_today(charity)
    custom = {cf.book_field(d): d for d in cf.definitions(charity.id)}
    drafts = []
    for number, cells in table.rows:
        draft = draft_row(number, cells, columns, today)
        _custom_cells(draft, cells, columns, custom)
        drafts.append(draft)
    _screen_identity(drafts, access, sensitive)
    _match_existing(charity.id, drafts, update)
    _require_for_create(drafts, update)
    _attach_existing_households(charity.id, drafts)
    if update:
        _households_of_updated(charity.id, drafts)
        _mark_updates_twice(drafts)
    _mark_duplicates(charity.id, drafts, update)
    labels = {key: d.label for key, d in custom.items()}
    return Plan(table, chosen, guessed, drafts, fields=fields, sensitive=sensitive, labels=labels)


def _missing_required(mapping: list, update: bool = False) -> list[str]:
    mapped = set(columns_of(mapping))
    if update and mapped & {"legacy_code", "file_number"}:
        return []  # rows that name no existing file still need a name and a household: a row error each
    missing = []
    if not mapped & {"first_name", "full_name"}:
        missing.append("first_name")
    if not mapped & {"household_ref", "household_head", "caregiver_name"}:
        missing.append("household_ref")
    return missing


# ── preview ──


def _action(draft: RowDraft, update: bool) -> str:
    if draft.errors:
        return "error"
    if draft.duplicate:
        return "duplicate"
    if update and draft.match_file_id:
        return "update" if draft.changes else "unchanged"
    return "create"


def _row_out(draft: RowDraft, update: bool = False, sensitive=spec.SENSITIVE_KEYS) -> dict:
    values = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in draft.values.items()}
    hidden = sorted(k for k in sensitive if values.pop(k, None) is not None)
    return {
        "row": draft.row,
        "action": _action(draft, update),
        "changes": draft.changes,
        "values": values,
        "hidden": hidden,
        "errors": draft.errors,
        "warnings": draft.warnings,
        "duplicate": draft.duplicate,
        "existing_household": draft.existing_household_id is not None,
    }


def _summary(drafts: list[RowDraft], update: bool = False) -> dict:
    actions = [_action(d, update) for d in drafts]
    return {
        "total": len(drafts),
        "to_create": actions.count("create"),
        "to_update": actions.count("update"),
        "unchanged": actions.count("unchanged"),
        "valid": sum(1 for d in drafts if not d.errors and not d.duplicate),
        "errors": sum(1 for d in drafts if d.errors),
        "duplicates_existing": sum(1 for d in drafts if d.duplicate and d.duplicate["source"] == "existing"),
        "duplicates_in_file": sum(1 for d in drafts if d.duplicate and d.duplicate["source"] == "file"),
        "households": len(
            {d.household_key or f"row-{d.row}" for d in drafts if not d.errors and not (update and d.match_file_id)}
        ),
    }


def _with_age_warnings(charity, drafts: list[RowDraft]) -> list[RowDraft]:
    """A child outside the organization's intake ages (on the intake date, else today): a warning, never a block."""
    settings, today = codes.settings_for(charity), charity_today(charity)
    for draft in drafts:
        age = classify.age_on(draft.values.get("date_of_birth"), draft.values.get("intake_date") or today)
        if age is not None and not settings.intake_min_age <= age <= settings.intake_max_age:
            draft.warnings.append({"field": "date_of_birth", "code": "age_out_of_intake_range"})
    return drafts


def _plan_changes(charity, drafts: list[RowDraft]) -> None:
    """The preview's "what will change" for each update row (compared with the file now; the dry run writes it)."""
    wanted = [d for d in drafts if d.match_file_id and not d.errors and not d.duplicate]
    if not wanted:
        return
    orphans = OrphanFile.objects.filter(charity=charity, id__in=[d.match_file_id for d in wanted]).select_related(
        "child", "household", "identity"
    )
    by_id = {orphan.id: orphan for orphan in orphans}
    for draft in wanted:
        if orphan := by_id.get(draft.match_file_id):
            draft.changes = sorted(planned_update(orphan, draft))


def preview_sync(
    charity, access: OrphanAccess, content: bytes, filename: str, mapping: list | None, options: dict | None = None
) -> dict:
    update = (options or {}).get("on_existing") == "update"
    plan = build_plan(charity, access, content, filename, mapping, update)
    if update:
        _plan_changes(charity, plan.drafts)

    def hides(key: str | None, guess: str | None) -> bool:
        # Also a column whose header reads as a sensitive one but was left unmapped or mapped elsewhere: an ID number
        # column is never echoed back.
        return key in plan.sensitive or guess in plan.sensitive

    columns = columns_out(plan.table, plan.mapping, plan.guessed, hides)
    for column in columns:
        if column["samples"] and _holds_accounts(column):
            column.update(samples=[], samples_hidden=True)

    return {
        "file_name": filename,
        "columns": columns,
        "fields": [
            {"key": f.key, "required": f.required, "sensitive": f.sensitive, "label": plan.labels.get(f.key, "")}
            for f in plan.fields
        ],
        "missing_required": _missing_required(plan.mapping, update),
        "identity_allowed": access.has("identity"),
        "on_existing": "update" if update else "skip",
        "rows": [_row_out(d, update, plan.sensitive) for d in _with_age_warnings(charity, plan.drafts)],
        "summary": _summary(plan.drafts, update),
    }


# ── commit ──


def _payload(draft: RowDraft, household_id, confirmed: bool) -> dict:
    v = draft.values
    identity = {k: v[k] for k in spec.IDENTITY_KEYS if v.get(k)}
    data = {"household_id": household_id, "identity": identity or None, "duplicates_confirmed": confirmed}
    if draft.match_beneficiary_id:
        data["beneficiary_id"] = draft.match_beneficiary_id
    else:
        data["child"] = {
            "first_name": v["first_name"],
            "last_name": v.get("last_name", ""),
            "gender": v.get("gender", ""),
            "date_of_birth": v.get("date_of_birth"),
            "notes": v.get("notes", ""),
        }
    data.update({attr: v[key] for key, (target, attr) in spec.TARGETS.items() if target == spec.FILE and key in v})
    for key, parent in PARENT_DATES.items():
        if key in v:
            data[f"{parent}_status_date"] = v[key]
        elif f"{key}_year" in v:
            data[f"{parent}_status_year"] = v[f"{key}_year"]
    data["custom"] = _custom_of(v, cf.FILE_PREFIX)
    data["household_custom"] = _custom_of(v, cf.HOUSEHOLD_PREFIX)
    return data


def _custom_of(values: dict, prefix: str) -> dict:
    return {key.removeprefix(prefix): value for key, value in values.items() if key.startswith(prefix)}


def _household_for(charity, user, draft: RowDraft, made: dict) -> tuple:
    """(household id, the key of a household this row opened or None). The caller records a new household only once
    the row's savepoint held: a refused first row rolls its household back, and its siblings must not join that."""
    if draft.existing_household_id:
        return draft.existing_household_id, None
    key = draft.household_key or f"row-{draft.row}"
    if key in made:
        return made[key], None
    from api.beneficiaries import services as beneficiary_services

    v = draft.values
    head = v.get("household_head") or v.get("caregiver_name") or f"Household {v.get('household_ref', draft.row)}"
    created = beneficiary_services._create_household_sync(
        charity,
        user,
        {
            "head_name": head[:255],
            "phone": v.get("household_phone", ""),
            "community": v.get("community", "")[:100],
            "country": v.get("country", "")[:120],
            "city": v.get("city", "")[:120],
            "district": v.get("district", ""),
            "address": v.get("address", ""),
            "family_size": v.get("family_size"),
        },
    )
    return created["id"], key


# ── update mode ──


def _current(orphan: OrphanFile, target: str, attr: str):
    if target == spec.FILE:
        return getattr(orphan, attr)
    if target == spec.CHILD:
        return getattr(orphan.child, attr)
    if target == spec.HOUSEHOLD:
        return getattr(orphan.household, attr)
    identity = getattr(orphan, "identity", None)
    return getattr(identity, attr) if identity is not None else ""


def _differs(key: str, current, value) -> bool:
    if key == "legacy_code":
        return _legacy_key(current or "") != _legacy_key(value)
    if key == "id_number":
        return (current or "") != duplicates.normalize_id(value)
    if isinstance(value, str):
        return (current or "").strip() != value.strip()
    return current != value


# A sheet saying "Bilinmiyor" for a parent says nothing: `unknown` is the empty default of the status (and would drop
# the child out of its class), so an update never writes it over a recorded status.
BLANK_CHOICES = {"father_status": c.ParentStatus.UNKNOWN, "mother_status": c.ParentStatus.UNKNOWN}


def _is_blank(key: str, value) -> bool:
    return key in BLANK_CHOICES and value == BLANK_CHOICES[key]


def _parent_date_change(orphan: OrphanFile, draft: RowDraft, key: str, parent: str) -> dict | None:
    """A full date replaces whatever is there; a bare year never replaces a full date of the same year (it would lose
    the day), and a year replacing a date clears the date: one of the two, never both."""
    when, year = draft.values.get(key), draft.values.get(f"{key}_year")
    current_date = getattr(orphan, f"{parent}_status_date")
    current_year = getattr(orphan, f"{parent}_status_year")
    if when is not None and (current_date != when or current_year is not None):
        return {f"{parent}_status_date": when, f"{parent}_status_year": None}
    if year is not None:
        same = current_date.year == year if current_date else current_year == year
        if not same:
            return {f"{parent}_status_date": None, f"{parent}_status_year": year}
    return None


def planned_update(orphan: OrphanFile, draft: RowDraft) -> dict:
    """{import key: what it writes} for the row's values that differ from the file. Only what the row says (a mapped,
    non-empty cell) is here: an empty cell never blanks a value. The child moves only when the row's household code is
    an existing household's."""
    planned: dict = {}
    for key, (target, attr) in spec.TARGETS.items():
        if key not in draft.values:
            continue
        current, value = _current(orphan, target, attr), draft.values[key]
        if _is_blank(key, value) or (key in draft.guessed and current):
            continue
        if _differs(key, current, value):
            planned[key] = value
    for key, parent in PARENT_DATES.items():
        if (change := _parent_date_change(orphan, draft, key, parent)) is not None:
            planned[key] = change
    custom_keys = [key for key in draft.values if key.startswith(cf.BOOK_PREFIXES)]
    if custom_keys:
        household = cf.household_values(orphan.household_id)
        for key in custom_keys:
            file_field = key.startswith(cf.FILE_PREFIX)
            store = (orphan.custom_values or {}) if file_field else household
            name = key.removeprefix(cf.FILE_PREFIX if file_field else cf.HOUSEHOLD_PREFIX)
            if store.get(name) != draft.values[key]:
                planned[key] = draft.values[key]
    if draft.existing_household_id and draft.existing_household_id != orphan.household_id:
        planned["household_ref"] = draft.existing_household_id
    return planned


def _workflow_warnings(orphan: OrphanFile, draft: RowDraft) -> list[dict]:
    """The status is the workflow's: an update never changes it, it says so."""
    status = draft.values.get("status")
    if status and status != orphan.status:
        return [{"field": "status", "code": "status_not_updated"}]
    return []


def _by_target(planned: dict, target: str) -> dict:
    return {attr: planned[key] for key, (kind, attr) in spec.TARGETS.items() if kind == target and key in planned}


def _move(charity, orphan: OrphanFile, child: Beneficiary, household_id) -> list[dict]:
    before = orphan.household_id
    household = BeneficiaryHousehold.objects.select_for_update().get(charity=charity, id=household_id)
    orphan.household = household
    child.household = household
    child.save(update_fields=["household", "updated_at"])
    return [{"field": "household", "before": str(before), "after": str(household.id)}]


def _apply_household(household: BeneficiaryHousehold, values: dict) -> list[dict]:
    changes = []
    for attr, value in values.items():
        before = getattr(household, attr)
        if before != value:
            setattr(household, attr, value)
            changes.append(
                {
                    "field": f"household.{attr}",
                    "household_id": str(household.id),
                    "before": files._value(before),
                    "after": files._value(value),
                }
            )
    if changes:
        household.save()
    return changes


def _apply_notes(child: Beneficiary, notes: str | None) -> list[dict]:
    if notes is None or child.notes == notes:
        return []
    before, child.notes = child.notes, notes
    child.save(update_fields=["notes", "updated_at"])
    return [{"field": "child.notes", "before": before, "after": notes}]


def _update_file(charity, user, access: OrphanAccess, draft: RowDraft, batch, today: date) -> dict:
    """Write one update row as an edit of the file would (books, care history, class, planned exit), under the row's
    savepoint. Answers the outcome (`updated` with the changed import keys, or `unchanged`)."""
    orphan = (
        OrphanFile.objects.select_for_update(of=("self",))
        .select_related("child", "household")
        .filter(charity=charity, id=draft.match_file_id)
        .first()
    )
    if orphan is None:
        files._refuse("error.orphans.file_not_found", 404)
    access.require_edit(orphan)
    planned = planned_update(orphan, draft)
    outcome = {
        "orphan_id": orphan.id,
        "file_number": orphan.file_number,
        "warnings": _workflow_warnings(orphan, draft),
    }
    if not planned:
        return {**outcome, "result": "unchanged", "fields": []}
    care_before = files._care_snapshot(orphan)
    child = orphan.child
    old_birth = child.date_of_birth
    changes = _move(charity, orphan, child, planned["household_ref"]) if "household_ref" in planned else []
    child_values = _by_target(planned, spec.CHILD)
    notes = child_values.pop("notes", None)
    changes += files._apply_child(child, child_values)
    changes += _apply_notes(child, notes)
    household_values = _by_target(planned, spec.HOUSEHOLD)
    if household_values:
        # Locked before it is read and saved: two imports updating one household (siblings in two sheets at once)
        # wait for each other instead of the later save writing back the earlier one's old values.
        orphan.household = BeneficiaryHousehold.objects.select_for_update().get(charity=charity, id=orphan.household_id)
    changes += _apply_household(orphan.household, household_values)
    file_values = _by_target(planned, spec.FILE)
    for key in PARENT_DATES:
        file_values.update(planned.get(key) or {})
    changes += files._apply_fields(orphan, file_values, today)
    custom_file, custom_household = files.checked_custom(
        charity.id,
        {"custom": _custom_of(planned, cf.FILE_PREFIX), "household_custom": _custom_of(planned, cf.HOUSEHOLD_PREFIX)},
        access,
    )
    changes += cf.apply_file(orphan, custom_file)
    if child.date_of_birth != old_birth:
        changes += files._follow_birth_date(orphan, child, file_values, codes.settings_for(charity))
    orphan.save()
    changes += cf.apply_household(charity.id, orphan.household_id, custom_household)
    identity = _by_target(planned, spec.IDENTITY)
    changes += files._apply_identity(orphan, identity or None, access)
    # A sensitive custom value is kept in the book as "changed" only, like identity: the batch cannot put it back.
    hidden_custom = any(change.get("hidden") for change in changes if change["field"].startswith(cf.BOOK_PREFIXES))
    if (care_after := files._care_snapshot(orphan)) != care_before:
        OrphanCareChange.objects.create(orphan=orphan, before=care_before, after=care_after, changed_by=user)
    OrphanChange.objects.create(
        orphan=orphan,
        action="updated",
        fields=changes,
        source=OrphanChange.Source.IMPORT,
        changed_by=user,
        import_batch=batch,
    )
    return {
        **outcome,
        "result": "updated",
        "fields": sorted(planned),
        "identity_changed": bool(identity) or hidden_custom,
    }


def _apply_update_row(charity, user, access, draft: RowDraft, batch, today) -> dict:
    name = f"{draft.values.get('first_name', '')} {draft.values.get('last_name', '')}".strip()
    if draft.duplicate:
        return {"row": draft.row, "result": "skipped", "name": name, "errors": [], "duplicate": draft.duplicate}
    try:
        with transaction.atomic():
            outcome = _update_file(charity, user, access, draft, batch, today)
    except HTTPException as refused:
        code = str(refused.detail).rsplit(".", 1)[-1]
        return {"row": draft.row, "result": "failed", "name": name, "errors": [{"field": "", "code": code}]}
    except DatabaseError:
        return {"row": draft.row, "result": "failed", "name": name, "errors": [{"field": "", "code": "save_failed"}]}
    return {"row": draft.row, "name": name, **outcome}


# ── create ──


def _apply_row(
    charity, user, access, draft: RowDraft, made: dict, batch, created: dict, mode: str, today, update: bool = False
) -> dict:
    name = f"{draft.values.get('first_name', '')} {draft.values.get('last_name', '')}".strip()
    if draft.errors:
        return {"row": draft.row, "result": "failed", "name": name, "errors": draft.errors}
    if update and draft.match_file_id:
        return _apply_update_row(charity, user, access, draft, batch, today)
    # A row naming a system file number is never a new file, whatever `on_duplicate` says.
    named_file = bool(draft.duplicate and "file_number" in draft.duplicate.get("by", []))
    if draft.duplicate and (mode == "skip" or named_file):
        return {"row": draft.row, "result": "skipped", "name": name, "errors": [], "duplicate": draft.duplicate}
    try:
        with transaction.atomic():
            household_id, opened = _household_for(charity, user, draft, made)
            data = _payload(draft, household_id, confirmed=bool(draft.duplicate))
            status = draft.values.get("status")
            orphan = files.create_file(charity, user, access, data, source="import", batch=batch, today=today)
            kept = _imported_status(orphan, status, user, access, today)
    except HTTPException as refused:
        code = str(refused.detail).rsplit(".", 1)[-1]
        return {"row": draft.row, "result": "failed", "name": name, "errors": [{"field": "", "code": code}]}
    except DatabaseError:
        # A unique clash or a value the database refuses: this row fails, its savepoint is rolled back, the rest go on.
        return {"row": draft.row, "result": "failed", "name": name, "errors": [{"field": "", "code": "save_failed"}]}
    if opened is not None:
        made[opened] = household_id
        created["households"].append(str(household_id))
    if not draft.match_beneficiary_id:
        created["beneficiaries"].append(str(orphan.child_id))
    return {
        "row": draft.row,
        "result": "created",
        "name": name,
        "orphan_id": orphan.id,
        "file_number": orphan.file_number,
        # A legacy status the importer may not keep (no `orphans.decide`): the file starts as a candidate.
        "warnings": [] if kept else [{"field": "status", "code": "status_needs_decision"}],
    }


def _imported_status(orphan, status: str | None, user, access: OrphanAccess, today: date) -> bool:
    """A legacy status from the table. Only someone holding `orphans.decide` keeps it (the status log says
    "imported"): the one four-eyes exception (`apps/orphans/workflow.py`). Anyone else's rows start as candidates and
    go through the workflow. "Awaiting decision" gets its pending decision, prepared by the importer, so someone else
    decides it (with the decider's warnings; no immediate notice per row — a 300-row legacy sheet would mail every
    decider 300 times; `decision_still_waiting` reminds after three days). An
    imported active file is not on the waiting list until someone puts it there: a list of children already in the
    programme says nothing about who still waits."""
    if not status or status == orphan.status:
        return True
    if not access.has("decide"):
        return False
    orphan.status, orphan.status_reason = status, IMPORTED
    orphan.status_changed_at = timezone.now()
    orphan.save(update_fields=["status", "status_reason", "status_changed_at", "updated_at"])
    orphan.status_log.update(to_status=status, reason=IMPORTED)
    if status == c.ProgramStatus.AWAITING_DECISION:
        OrphanDecision.objects.create(
            charity_id=orphan.charity_id,
            orphan=orphan,
            kind=c.DecisionKind.ACCEPT_OR_REJECT,
            from_status=status,
            prepared_by=user,
            warnings=[IMPORTED, *workflow.warnings_for(orphan, today)],
        )
    return True


RESULTS = ("created", "updated", "unchanged", "skipped", "failed")


def commit_sync(charity, user, access: OrphanAccess, content: bytes, filename: str, mapping, options: dict) -> dict:
    update = options.get("on_existing") == "update"
    plan = build_plan(charity, access, content, filename, mapping, update)
    if _missing_required(plan.mapping, update):
        raise reader.TableError("error.import.required_fields_missing")
    dry_run, mode = options.get("dry_run", True), options.get("on_duplicate", "skip")
    today = charity_today(charity)
    outcomes: list[dict] = []
    created = {"beneficiaries": [], "households": []}
    with change_context.nested(source=change_context.Source.IMPORT, label=HISTORY_LABEL):
        with transaction.atomic():
            batch = (
                None
                if dry_run
                else OrphanImport.objects.create(charity=charity, file_name=filename[:255], created_by=user)
            )
            made: dict = {}
            for draft in plan.drafts:
                outcomes.append(_apply_row(charity, user, access, draft, made, batch, created, mode, today, update))
            counts = {k: sum(1 for o in outcomes if o["result"] == k) for k in RESULTS}
            if dry_run:
                transaction.set_rollback(True)
            else:
                batch.total = len(outcomes)
                batch.created_count, batch.skipped_count, batch.failed_count = (
                    counts["created"],
                    counts["skipped"],
                    counts["failed"],
                )
                batch.updated_count, batch.unchanged_count = counts["updated"], counts["unchanged"]
                batch.updated_files = [str(o["orphan_id"]) for o in outcomes if o["result"] == "updated"]
                # The books keep identity changes only as "changed": a batch that wrote one cannot put it back.
                batch.restorable = not any(o.get("identity_changed") for o in outcomes)
                batch.created_beneficiaries = created["beneficiaries"]
                batch.created_households = created["households"]
                batch.save()
    open_items = 0
    if not dry_run and counts["created"]:
        made_ids = [o["orphan_id"] for o in outcomes if o["result"] == "created"]
        open_items = len(files.open_items_sync(charity, access, only_ids=made_ids))
    rows = []
    for outcome in outcomes:
        row = {k: (str(v) if k == "orphan_id" else v) for k, v in outcome.items() if k != "identity_changed"}
        if dry_run:
            row.pop("orphan_id", None)
            row.pop("file_number", None)
        rows.append(row)
    return {
        **counts,
        "total": len(outcomes),
        "dry_run": dry_run,
        "on_existing": "update" if update else "skip",
        "import_id": batch.id if batch is not None else None,
        # False once a row wrote identity or sensitive custom values: the batch's rollback is then refused.
        "restorable": not any(o.get("identity_changed") for o in outcomes),
        "open_items": open_items,
        "rows": rows,
    }


# ── batches ──


def batch_out(batch: OrphanImport) -> dict:
    return {
        "id": batch.id,
        "file_name": batch.file_name,
        "total": batch.total,
        "created": batch.created_count,
        "skipped": batch.skipped_count,
        "failed": batch.failed_count,
        "updated": batch.updated_count,
        "unchanged": batch.unchanged_count,
        "state": batch.state,
        # An update batch that wrote identity values cannot be rolled back (their earlier values are not kept).
        "rollbackable": batch.state == OrphanImport.State.DONE and (batch.restorable or not batch.updated_files),
        "created_by": {"id": batch.created_by.id, "name": batch.created_by.full_name} if batch.created_by else None,
        "created_at": batch.created_at,
        "rolled_back_at": batch.rolled_back_at,
    }


def batches_sync(charity) -> list[dict]:
    return [batch_out(b) for b in OrphanImport.objects.filter(charity=charity).select_related("created_by")[:100]]


def _blocked() -> HTTPException:
    return HTTPException(status_code=409, detail="error.orphans.rollback_blocked")


def _files_worked_on(orphans: list) -> bool:
    return (
        OrphanChange.objects.filter(orphan__in=orphans).exclude(action="created").exists()
        or OrphanDocument.objects.filter(orphan__in=orphans).exists()
        or OrphanConsent.objects.filter(orphan__in=orphans).exists()
        or OrphanMedia.objects.filter(orphan__in=orphans).exists()
        # Anything of the workflow or the monitoring (a pending decision the import itself opened is its own).
        or OrphanDecision.objects.filter(orphan__in=orphans).exclude(outcome=c.DecisionOutcome.PENDING).exists()
        or OrphanVisit.objects.filter(orphan__in=orphans).exists()
        or OrphanWellbeing.objects.filter(orphan__in=orphans).exists()
        or OrphanTask.objects.filter(orphan__in=orphans).exists()
        or OrphanGoal.objects.filter(orphan__in=orphans).exists()
    )


def _worked_on_since(rows: list, cutoff) -> bool:
    """Whether the batch's children or households (`rows`, one model) were saved after the import (`cutoff`: the last
    file the batch wrote), or whether deleting them would delete or detach anything but the rows the import itself
    made — case notes, status changes, aid records, feedback, files, survey answers, links."""
    if not rows:
        return False
    if any(row.updated_at > cutoff for row in rows):
        return True
    model = type(rows[0])
    collector = Collector(using=router.db_for_write(model))
    try:
        collector.collect(rows)
    except ProtectedError, RestrictedError:
        return True
    for related, instances in collector.data.items():
        # The household's custom values the import itself wrote go with the household.
        made_here = related is OrphanHouseholdValues and all(row.updated_at <= cutoff for row in instances)
        if related is not model and instances and not made_here:
            return True
    for queryset in collector.fast_deletes:
        if queryset.model is OrphanHouseholdValues:
            queryset = queryset.filter(updated_at__gt=cutoff)
        if queryset.exists():
            return True
    # A sealed protection record on the household is only detached, never "worked on": a refusal because of it would
    # tell the importer it exists (`shield.blocks_when_detached`; the record keeps the household code).
    return any(
        len(group) if isinstance(group, list | set | tuple) else group.exists()
        for (fk, _value), groups in collector.field_updates.items()
        if shield.blocks_when_detached(fk.model._meta.label)
        for group in groups
    )


def _restored_value(model, attr: str, value):
    field = model._meta.get_field(attr)
    if value is None or value == "":
        return value if field.null or value == "" else field.get_default()
    return field.to_python(value)


def _restored_custom(store: dict | None, name: str, prefix: str, before) -> dict:
    store = dict(store or {})
    key = name.removeprefix(prefix)
    if before is None:
        store.pop(key, None)
    else:
        store[key] = before
    return store


def _restore_updates(charity, user, batch, cutoff) -> None:
    """Put back the values an update batch replaced, from its own book entries (`OrphanChange.import_batch`), newest
    first. Refused (409, nothing changed) when the batch wrote identity values (kept only as "changed"), or when the
    files, children or households were touched after the batch (a later edit would be overwritten silently)."""
    entries = list(OrphanChange.objects.filter(import_batch=batch).order_by("-id"))
    if not entries:
        return
    if not batch.restorable:
        raise HTTPException(status_code=409, detail="error.orphans.rollback_not_restorable")
    orphan_ids = {entry.orphan_id for entry in entries}
    orphans = {
        o.id: o for o in OrphanFile.objects.select_for_update(of=("self",)).filter(charity=charity, id__in=orphan_ids)
    }
    if OrphanChange.objects.filter(orphan_id__in=orphan_ids, id__gt=entries[0].id).exists():
        raise _blocked()
    children = {
        b.id: b
        for b in Beneficiary.objects.select_for_update().filter(
            charity=charity, id__in=[o.child_id for o in orphans.values()]
        )
    }
    household_ids = (
        {o.household_id for o in orphans.values()}
        | {UUID(f["household_id"]) for entry in entries for f in entry.fields if f.get("household_id")}
        | {UUID(f["before"]) for entry in entries for f in entry.fields if f.get("field") == "household"}
    )
    households = {
        h.id: h for h in BeneficiaryHousehold.objects.select_for_update().filter(charity=charity, id__in=household_ids)
    }
    custom_rows = {
        row.household_id: row
        for row in OrphanHouseholdValues.objects.select_for_update().filter(
            charity=charity,
            household_id__in={
                UUID(f["household_id"])
                for entry in entries
                for f in entry.fields
                if f.get("field", "").startswith(cf.HOUSEHOLD_PREFIX)
            },
        )
    }
    rows = [*orphans.values(), *children.values(), *households.values(), *custom_rows.values()]
    if any(row.updated_at > cutoff for row in rows) or not household_ids <= households.keys():
        # Touched since, or a household a child came from was deleted meanwhile: nothing to move it back to.
        raise _blocked()
    restored: dict = {}
    for entry in entries:
        orphan = orphans[entry.orphan_id]
        child = children[orphan.child_id]
        restored.setdefault(orphan.id, (orphan, files._care_snapshot(orphan), []))
        for change in reversed(entry.fields):
            name, before = change["field"], change.get("before")
            if name.startswith(cf.FILE_PREFIX):
                orphan.custom_values = _restored_custom(orphan.custom_values, name, cf.FILE_PREFIX, before)
            elif name.startswith(cf.HOUSEHOLD_PREFIX):
                row = custom_rows[UUID(change["household_id"])]
                row.values = _restored_custom(row.values, name, cf.HOUSEHOLD_PREFIX, before)
            elif name == "household":
                orphan.household_id = child.household_id = UUID(before)
            elif name.startswith("child."):
                attr = name.removeprefix("child.")
                setattr(child, attr, _restored_value(Beneficiary, attr, before))
            elif name.startswith("household."):
                attr = name.removeprefix("household.")
                household = households[UUID(change["household_id"])]
                setattr(household, attr, _restored_value(BeneficiaryHousehold, attr, before))
            else:
                setattr(orphan, name, _restored_value(OrphanFile, name, before))
            restored[orphan.id][2].append({**change, "before": change.get("after"), "after": before})
    for row in rows:
        row.save()
    for orphan, care_before, changes in restored.values():
        if (care_after := files._care_snapshot(orphan)) != care_before:
            OrphanCareChange.objects.create(orphan=orphan, before=care_before, after=care_after, changed_by=user)
        OrphanChange.objects.create(
            orphan=orphan,
            action="import_rolled_back",
            fields=changes,
            source=OrphanChange.Source.IMPORT,
            changed_by=user,
        )


def _undo_joined_household_values(charity, batch, orphans, cutoff) -> None:
    """A new file of the batch that joined a household already there filled that household's empty custom values
    (`apply_household(only_empty=True)`, booked on the file's "created" entry): empty them again. Refused when the
    household's values were saved after the batch (someone's later work)."""
    made = {str(household_id) for household_id in batch.created_households}
    filled: dict = {}
    for entry in OrphanChange.objects.filter(orphan__in=orphans, action="created"):
        for change in entry.fields:
            name, household_id = change.get("field", ""), change.get("household_id")
            if name.startswith(cf.HOUSEHOLD_PREFIX) and household_id and household_id not in made:
                filled.setdefault(UUID(household_id), set()).add(name.removeprefix(cf.HOUSEHOLD_PREFIX))
    if not filled:
        return
    rows = OrphanHouseholdValues.objects.select_for_update().filter(charity=charity, household_id__in=filled)
    for row in rows:
        if row.updated_at > cutoff:
            raise _blocked()
        row.values = {key: value for key, value in (row.values or {}).items() if key not in filled[row.household_id]}
        row.save()


def rollback_sync(charity, user, batch_id) -> dict:
    """Delete what the batch made and put back what it updated. Refused (409 `rollback_blocked`, nothing changed)
    once anything was recorded on it after the import, in this module or in the beneficiaries module; 409
    `rollback_not_restorable` for an update batch that wrote identity values."""
    with transaction.atomic():
        batch = OrphanImport.objects.select_for_update().filter(charity=charity, id=batch_id).first()
        if batch is None:
            raise HTTPException(status_code=404, detail="error.orphans.import_not_found")
        if batch.state != OrphanImport.State.DONE:
            raise HTTPException(status_code=409, detail="error.orphans.import_rolled_back")
        orphans = list(OrphanFile.objects.select_for_update().filter(charity=charity, import_batch=batch))
        if _files_worked_on(orphans):
            raise _blocked()
        # Every row of the batch was written before its last file or book entry; anything later is someone's work. (A
        # batch whose last file was deleted since compares against an earlier file: refused rather than guessed.)
        last_update = OrphanChange.objects.filter(import_batch=batch).order_by("-changed_at").first()
        cutoff = max(
            [orphan.created_at for orphan in orphans] + ([last_update.changed_at] if last_update else []),
            default=batch.created_at,
        )
        with change_context.nested(source=change_context.Source.IMPORT, label="table_import_rollback"):
            _restore_updates(charity, user, batch, cutoff)
            _undo_joined_household_values(charity, batch, orphans, cutoff)
            for orphan in orphans:
                orphan.delete()
            # Locked before the "worked on since" check: a note or aid record written meanwhile waits for this
            # transaction and then fails, instead of being deleted with the child unseen (PostgreSQL).
            children = list(
                Beneficiary.objects.select_for_update(of=("self",)).filter(
                    charity=charity, id__in=batch.created_beneficiaries, orphan_file__isnull=True
                )
            )
            if _worked_on_since(children, cutoff):
                raise _blocked()
            for child in children:
                child.delete()
            households = [
                household
                for household in BeneficiaryHousehold.objects.select_for_update().filter(
                    charity=charity, id__in=batch.created_households
                )
                if not household.members.exists() and not household.orphan_files.exists()
            ]
            if _worked_on_since(households, cutoff):
                raise _blocked()
            for household in households:
                household.delete()
        batch.state = OrphanImport.State.ROLLED_BACK
        batch.rolled_back_by, batch.rolled_back_at = user, timezone.now()
        batch.save()
    return batch_out(batch)


def template_bytes(charity=None) -> bytes:
    headers = [header for header, _, _ in spec.TEMPLATE_COLUMNS]
    example = [value for _, value, _ in spec.TEMPLATE_COLUMNS]
    notes = [spec.TEMPLATE_NOTES_INTRO, *((header, note) for header, _, note in spec.TEMPLATE_COLUMNS if note)]
    for definition in cf.definitions(charity.id) if charity is not None else ():
        # The organization's own fields, headed by their labels (the import maps them back by label).
        headers.append(definition.label)
        example.append("")
        if definition.options:
            notes.append((definition.label, " / ".join(definition.options)))
    return build_template(
        sheet_title="Child files", headers=headers, examples=[example], notes_title="Notes", notes=notes
    )
