"""Staff import of volunteers from a spreadsheet: preview, then commit.

The preview never writes. The commit re-reads the same file with the mapping the
person confirmed, re-checks every row, and writes row by row through the module's
services inside one transaction and one change-history request (source "import",
label "volunteer_import"), so the whole import is a single undo step.
Sensitive columns are imported but only echoed to people who may see them.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone

from django.db import IntegrityError, transaction
from fastapi import HTTPException
from pydantic import ValidationError

from api.table_import import reader
from api.table_import.mapping import columns_of, resolve_mapping
from api.table_import.preview import columns_out
from api.table_import.template import build_template
from api.table_import.values import fold_key
from apps.history import context as change_context
from apps.volunteers import minors
from apps.volunteers.models import Volunteer, VolunteerLanguage, VolunteerSkill, VolunteerStatusLog

from . import import_fields as spec
from . import services
from .import_rows import RowDraft, draft_row, existing_volunteers, mark_duplicates
from .schemas import VolunteerCreate

HISTORY_LABEL = "volunteer_import"
_STATUS_STAMPS = {
    "under_review": ("reviewed_at",),
    "approved": ("approved_at",),
    "active": ("approved_at", "activated_at"),
    "inactive": ("approved_at", "deactivated_at"),
    "rejected": ("rejected_at",),
    "leaved": ("leaved_at",),
}


@dataclass
class Viewer:
    """What the person importing may see and do."""

    can_see_sensitive: bool
    can_view: bool
    can_edit: bool


@dataclass
class Plan:
    table: reader.Table
    mapping: list[str | None]
    guessed: list[str | None]
    drafts: list[RowDraft]


def build_plan(charity_id, content: bytes, filename: str, mapping: list | None, today: date | None = None) -> Plan:
    table = reader.read_table(content, filename)
    chosen, guessed = resolve_mapping(mapping, table.header, spec.FIELDS)
    today = today or date.today()
    drafts = [draft_row(number, cells, chosen, today) for number, cells in table.rows]
    mark_duplicates(drafts, existing_volunteers(charity_id))
    return Plan(table=table, mapping=chosen, guessed=guessed, drafts=drafts)


def _missing_required(mapping: list[str | None]) -> list[str]:
    mapped = set(columns_of(mapping))
    missing = []
    if not mapped & {"first_name", "full_name"}:
        missing.append("first_name")
    if not mapped & {"last_name", "full_name"}:
        missing.append("last_name")
    if "email" not in mapped:
        missing.append("email")
    return missing


# ── preview ──


def _columns(plan: Plan, viewer: Viewer) -> list[dict]:
    def hides(key: str | None, _guess: str | None) -> bool:
        return key in spec.SENSITIVE_KEYS and not viewer.can_see_sensitive

    return columns_out(plan.table, plan.mapping, plan.guessed, hides)


def _row_out(draft: RowDraft, viewer: Viewer) -> dict:
    values = dict(draft.values)
    hidden = []
    if not viewer.can_see_sensitive:
        hidden = [key for key in spec.SENSITIVE_KEYS if values.pop(key, None)]
    duplicate = draft.duplicate
    if duplicate:
        by = [kind if kind != "national_id" or viewer.can_see_sensitive else "sensitive" for kind in duplicate["by"]]
        duplicate = {**duplicate, "by": by, "volunteer": duplicate["volunteer"] if viewer.can_view else None}
    return {
        "row": draft.row,
        "values": values,
        "hidden": sorted(hidden),
        "errors": draft.errors,
        "warnings": draft.warnings,
        "duplicate": duplicate,
        "restores": draft.restore_id is not None,
        "actions": draft.actions,
    }


def _summary(drafts: list[RowDraft]) -> dict:
    return {
        "total": len(drafts),
        "valid": sum(1 for d in drafts if not d.errors),
        "errors": sum(1 for d in drafts if d.errors),
        "warnings": sum(1 for d in drafts if d.warnings and not d.errors),
        "duplicates_existing": sum(1 for d in drafts if d.duplicate and d.duplicate["source"] == "existing"),
        "duplicates_in_file": sum(1 for d in drafts if d.duplicate and d.duplicate["source"] == "file"),
        "restores": sum(1 for d in drafts if d.restore_id and not d.errors),
    }


def preview_sync(charity, content: bytes, filename: str, mapping: list | None, viewer: Viewer) -> dict:
    plan = build_plan(charity.id, content, filename, mapping)
    return {
        "file_name": filename,
        "columns": _columns(plan, viewer),
        "fields": [
            {"key": f.key, "required": f.required, "sensitive": f.sensitive, "multiple": f.multiple}
            for f in spec.FIELDS
        ],
        "missing_required": _missing_required(plan.mapping),
        "rows": [_row_out(draft, viewer) for draft in plan.drafts],
        "summary": _summary(plan.drafts),
        "can_update": viewer.can_edit,
        "default_statuses": list(spec.DEFAULT_STATUSES),
    }


# ── commit ──


def _status_fields(status: str) -> dict:
    now = datetime.now(timezone.utc)
    return {"status": status, **dict.fromkeys(_STATUS_STAMPS.get(status, ()), now)}


def _add_sublists(volunteer: Volunteer, draft: RowDraft) -> int:
    """Skills and languages the volunteer doesn't have yet (by name, any case)."""
    have_skills = {fold_key(name) for name in volunteer.skills.values_list("name", flat=True)}
    have_languages = {fold_key(name) for name in volunteer.languages.values_list("language", flat=True)}
    added = 0
    for order, skill in enumerate(draft.skills):
        if fold_key(skill["name"]) not in have_skills:
            VolunteerSkill.objects.create(volunteer=volunteer, **{**skill, "sort_order": order})
            added += 1
    for order, language in enumerate(draft.languages):
        if fold_key(language["language"]) not in have_languages:
            VolunteerLanguage.objects.create(volunteer=volunteer, **{**language, "sort_order": order})
            added += 1
    return added


def _log_status(volunteer: Volunteer, from_status: str, user) -> None:
    if volunteer.status != Volunteer.Status.APPLIED:
        VolunteerStatusLog.objects.create(
            volunteer=volunteer, from_status=from_status, to_status=volunteer.status, changed_by=user
        )


def _create(charity, user, draft: RowDraft, default_status: str) -> Volunteer:
    data = VolunteerCreate.model_validate(draft.data).model_dump()
    data.update(_status_fields(draft.status or default_status))
    volunteer = services.create_volunteer_sync(charity, data, user)
    _add_sublists(volunteer, draft)
    _log_status(volunteer, "", user)
    return volunteer


def _restore(charity, user, draft: RowDraft, default_status: str) -> Volunteer:
    """The e-mail belongs to a deleted volunteer (e.g. an undone import): bring that record back."""
    volunteer = Volunteer.objects.get(id=draft.restore_id, charity=charity, is_deleted=True)
    previous = volunteer.status
    data = VolunteerCreate.model_validate(draft.data).model_dump(exclude_unset=True)
    data.update(_status_fields(draft.status or default_status), is_deleted=False)
    # A record deleted because staff verified an age under 18 does not come back through a file without the date.
    services.refuse_under_minimum_age(data.get("date_of_birth") or volunteer.date_of_birth)
    services.update_volunteer_sync(volunteer, data)
    _add_sublists(volunteer, draft)
    if volunteer.status != previous:
        _log_status(volunteer, previous, user)
    return volunteer


def _is_empty(value) -> bool:
    return value in (None, "", [], {})


def _fill_empty(charity, draft: RowDraft) -> tuple[Volunteer, bool]:
    """Only what the volunteer's record lacks: empty fields, missing consent, new skills/languages/interests."""
    volunteer = Volunteer.objects.get(id=draft.match_id, charity=charity, is_deleted=False)
    data = VolunteerCreate.model_validate(draft.data).model_dump(exclude_unset=True)
    changes: dict = {}
    for name, value in data.items():
        if name in ("email", "first_name", "last_name"):
            continue
        if name == "agreed_data_privacy":
            if value and not volunteer.agreed_data_privacy_at:
                changes[name] = True
        elif name == "interests":
            known = {fold_key(i) for i in volunteer.interests or []}
            extra = [i for i in value if fold_key(i) not in known]
            if extra:
                changes[name] = [*(volunteer.interests or []), *extra]
        elif _is_empty(getattr(volunteer, name)) and not _is_empty(value):
            changes[name] = value
    if changes:
        services.update_volunteer_sync(volunteer, changes)
    added = _add_sublists(volunteer, draft)
    return volunteer, bool(changes or added)


def _outcome(draft: RowDraft, result: str, volunteer: Volunteer | None = None, errors=None) -> dict:
    name = f"{draft.values.get('first_name', '')} {draft.values.get('last_name', '')}".strip()
    return {
        "row": draft.row,
        "result": result,
        "volunteer_id": volunteer.id if volunteer else None,
        "name": volunteer.full_name if volunteer else name,
        "errors": errors or [],
    }


def _apply(charity, user, draft: RowDraft, action: str, default_status: str) -> dict:
    if action == "error":
        return _outcome(draft, "failed", errors=draft.errors)
    if action == "skip":
        return _outcome(draft, "skipped")
    try:
        with transaction.atomic():
            if action == "create":
                return _outcome(draft, "created", _create(charity, user, draft, default_status))
            if action == "restore":
                return _outcome(draft, "restored", _restore(charity, user, draft, default_status))
            volunteer, changed = _fill_empty(charity, draft)
            return _outcome(draft, "updated" if changed else "unchanged", volunteer)
    except HTTPException as exc:  # e.g. the e-mail was taken meanwhile
        field = "date_of_birth" if exc.detail == minors.UNDER_MINIMUM_AGE else "email"
        return _outcome(draft, "failed", errors=[{"field": field, "code": str(exc.detail).rsplit(".", 1)[-1]}])
    except IntegrityError, ValidationError, Volunteer.DoesNotExist:
        return _outcome(draft, "failed", errors=[{"field": "", "code": "save_failed"}])


def _counts(outcomes: list[dict]) -> dict:
    keys = ("created", "updated", "restored", "unchanged", "skipped", "failed")
    return {key: sum(1 for o in outcomes if o["result"] == key) for key in keys}


def commit_sync(charity, user, content: bytes, filename: str, mapping: list | None, options: dict) -> dict:
    plan = build_plan(charity.id, content, filename, mapping)
    if _missing_required(plan.mapping):
        raise reader.TableError("error.import.required_fields_missing")
    mode, dry_run = options["on_duplicate"], options["dry_run"]
    outcomes: list[dict] = []
    with change_context.nested(source=change_context.Source.IMPORT, label=HISTORY_LABEL) as ctx:
        with transaction.atomic():
            for draft in plan.drafts:
                outcomes.append(_apply(charity, user, draft, draft.actions[mode], options["default_status"]))
            if dry_run:
                transaction.set_rollback(True)
    counts = _counts(outcomes)
    wrote = counts["created"] + counts["updated"] + counts["restored"]
    return {
        **counts,
        "total": len(outcomes),
        "dry_run": dry_run,
        "request_id": ctx.request_id if wrote and not dry_run else None,
        "rows": [o for o in outcomes if o["result"] != "skipped" or o["errors"]],
    }


def template_bytes() -> bytes:
    headers = [header for header, _, _ in spec.TEMPLATE_COLUMNS]
    example = [value for _, value, _ in spec.TEMPLATE_COLUMNS]
    notes = [spec.TEMPLATE_NOTES_INTRO, *((header, note) for header, _, note in spec.TEMPLATE_COLUMNS if note)]
    return build_template(
        sheet_title="Volunteers", headers=headers, examples=[example], notes_title="Notes", notes=notes
    )
