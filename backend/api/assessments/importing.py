"""Import households, their assessments and rosters from a spreadsheet: template, preview, commit, rollback.

Same pieces as the volunteer import (`api/table_import`: reader, header mapping, TR value cleaners,
template). The preview and a dry-run commit write nothing (a dry run runs the real save inside a transaction that
is rolled back, so it reports exactly what would happen, roster decisions included). A commit writes each
household through the same service the screens use (`services.save_assessment_sync`, source "import"), inside one
change-history request, and keeps an `AssessmentImport` row naming what it created, so the whole import can be
rolled back while nothing else depends on it. The file goes again with the commit (never rows from a browser).

Duplicates: a household reference equal to an existing household code attaches to that household; the same head
of household + phone attaches to that household; a reference already imported into the round is skipped. All
three are warnings, never a second household. Roster rows go through the same matcher as the phone form.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import router, transaction
from django.db.models import ProtectedError, Q, RestrictedError
from django.db.models.deletion import Collector
from django.utils import timezone
from fastapi import HTTPException
from pydantic import ValidationError

from api.table_import import reader
from api.table_import.mapping import columns_of, resolve_mapping
from api.table_import.preview import columns_out
from api.table_import.template import build_template
from api.table_import.values import (
    fold_key,
    match_choice,
    parse_amount,
    parse_bool,
    parse_date,
    split_full_name,
    split_list,
)
from apps.assessments.models import (
    AssessmentAccessLog,
    AssessmentImport,
    AssessmentMember,
    AssessmentRound,
    HouseholdAssessment,
)
from apps.assessments.sensitive import groups_needing_consent
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.history import context as change_context
from apps.history.models import ChangeLog
from apps.orphans import shield

from . import import_fields as spec
from . import services
from .access import Viewer
from .names import ref_key
from .schemas import AssessmentIn

HISTORY_LABEL = "assessment_import"
_NEW_HOUSEHOLD_KEYS = ("phone", "address", "community", "district", "city", "country")
_LOOKUPS = {
    key: {fold_key(w): v for w, v in spec.lookup_for(values).items()} for key, values in spec.CHOICE_SETS.items()
}


@dataclass
class Draft:
    ref: str
    rows: list[int] = field(default_factory=list)
    data: dict = field(default_factory=dict)
    members: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    household_id: object = None
    skip: bool = False

    def problem(self, row: int, field_key: str, code: str, warning: bool = False) -> None:
        (self.warnings if warning else self.errors).append({"row": row, "field": field_key, "code": code})


def _parse(key: str, text: str):
    if key in spec.INT_FIELDS:
        digits = text[:-2] if text.endswith(".0") else text
        if not digits.strip().isdigit():
            raise ValueError("invalid_number")
        return int(digits.strip())
    if key in spec.DATE_FIELDS:
        try:
            parsed = parse_date(text)
        except ValueError:
            raise ValueError("invalid_date") from None
        return parsed
    if key in spec.BOOL_FIELDS:
        try:
            return parse_bool(text)
        except ValueError:
            raise ValueError("invalid_yes_no") from None
    if key in spec.DECIMAL_FIELDS:
        try:
            return Decimal(text) if isinstance(text, reader.NumberCell) else parse_amount(text)
        except ValueError:
            raise ValueError("invalid_number") from None
    if key in spec.CHOICE_SETS:
        lookup = _LOOKUPS[key]
        try:
            if key in spec.MULTI_KEYS:
                return [match_choice(item, lookup) for item in split_list(text)]
            return match_choice(text, lookup)
        except ValueError:
            raise ValueError("invalid_choice") from None
    return text.strip()


def _drafts(table: reader.Table, mapping: list[str | None]) -> list[Draft]:
    columns = columns_of(mapping)
    by_ref: dict[str, Draft] = {}
    order: list[str] = []
    for number, cells in table.rows:
        written = {key: cells[indexes[0]] for key, indexes in columns.items()}
        values = {
            key: cell if isinstance(cell, reader.NumberCell) else cell.strip()
            for key, cell in written.items()
            if cell.strip()
        }
        ref = values.pop("household_ref", "")
        if not ref:
            orphan = Draft(ref="", rows=[number])
            orphan.problem(number, "household_ref", "required")
            order.append(f"__row{number}")
            by_ref[f"__row{number}"] = orphan
            continue
        key = ref_key(ref)
        draft = by_ref.get(key)
        if draft is None:
            draft = by_ref[key] = Draft(ref=ref[:100])
            order.append(key)
        draft.rows.append(number)
        member: dict = {}
        for field_key, text in values.items():
            try:
                value = _parse(field_key, text)
            except ValueError as problem:
                draft.problem(number, field_key, str(problem))
                continue
            if value in (None, "", []):
                continue
            if field_key in spec.MEMBER_KEYS:
                member[field_key] = value
            elif field_key in draft.data and draft.data[field_key] != value:
                draft.problem(number, field_key, "conflicting_value", warning=True)
            else:
                draft.data.setdefault(field_key, value)
        if member.get("member_name"):
            given, family = split_full_name(member["member_name"])
            draft.members.append(
                {
                    "given_name": (given or member["member_name"])[:150],
                    "family_name": family[:150],
                    "birth_year": member.get("member_birth_year"),
                    "gender": member.get("member_gender", ""),
                    "relation": member.get("member_relation", ""),
                    "school_work": member.get("member_school_work", ""),
                    "needs": member.get("member_needs", []),
                    "_row": number,
                }
            )
        elif member:
            draft.problem(number, "member_name", "required")
    return [by_ref[k] for k in order]


def _resolve_households(charity, round_: AssessmentRound | None, drafts: list[Draft]) -> None:
    codes = {
        ref_key(code): hid
        for hid, code in BeneficiaryHousehold.objects.filter(charity=charity).exclude(code="").values_list("id", "code")
    }
    imported = set()
    if round_ is not None:
        imported = {
            ref_key(code)
            for code in HouseholdAssessment.objects.filter(round=round_)
            .exclude(legacy_code="")
            .values_list("legacy_code", flat=True)
        }
    seen_households: dict = {}
    index = services.household_index(charity)
    for draft in drafts:
        if not draft.ref:
            continue
        first = draft.rows[0]
        if not draft.data.get("head_full_name"):
            head = next((m for m in draft.members if m["relation"] == "head"), None)
            if head:
                draft.data["head_full_name"] = f"{head['given_name']} {head['family_name']}".strip()
        if ref_key(draft.ref) in imported:
            draft.skip = True
            draft.problem(first, "household_ref", "already_imported", warning=True)
            continue
        if ref_key(draft.ref) in codes:
            draft.household_id = codes[ref_key(draft.ref)]
            draft.problem(first, "household_ref", "existing_household_code", warning=True)
        elif draft.data.get("head_full_name"):
            same = services.matching_household(
                charity, draft.data["head_full_name"], str(draft.data.get("phone", "")), index
            )
            if same is not None:
                draft.household_id = same.id
                draft.problem(first, "head_full_name", "existing_household_head_phone", warning=True)
        else:
            draft.problem(first, "head_full_name", "head_required")
        if draft.household_id is not None:
            if draft.household_id in seen_households:
                draft.problem(first, "household_ref", "duplicate_in_file")
            seen_households[draft.household_id] = draft.ref


def _payload(round_id, draft: Draft) -> dict:
    data = {k: v for k, v in draft.data.items() if k not in _NEW_HOUSEHOLD_KEYS and k != "head_full_name"}
    data["head_full_name"] = draft.data.get("head_full_name", "")
    for key in ("city", "country"):
        if key in draft.data:
            data[key] = draft.data[key]
    payload = {
        **data,
        "round_id": round_id,
        "legacy_code": draft.ref,
        "members": [{k: v for k, v in m.items() if k != "_row"} for m in draft.members],
    }
    if draft.household_id is not None:
        payload["household_id"] = draft.household_id
    else:
        payload["household"] = {
            "head_name": draft.data.get("head_full_name", ""),
            **{k: str(draft.data[k]) for k in _NEW_HOUSEHOLD_KEYS if k in draft.data},
        }
    return payload


def _validated(round_id, draft: Draft) -> dict | None:
    try:
        payload = AssessmentIn.model_validate(_payload(round_id, draft)).model_dump(exclude_unset=True)
    except ValidationError as exc:
        for err in exc.errors():
            message = str(err.get("msg", ""))
            code = (
                message.split("error.assessments.", 1)[1].split(":", 1)[0]
                if "error.assessments." in message
                else "invalid"
            )
            draft.problem(draft.rows[0] if draft.rows else 0, ".".join(str(p) for p in err.get("loc", ())), code)
        return None
    if not payload.get("consent_given") and groups_needing_consent(payload):
        # Kept (an old sheet is still the record), but consent-less: on the `consent_missing` list.
        # A protection concern alone needs no consent, so it brings no warning.
        draft.problem(draft.rows[0] if draft.rows else 0, "consent_given", "special_needs_consent", warning=True)
    return payload


@dataclass
class Plan:
    table: reader.Table
    mapping: list[str | None]
    guessed: list[str | None]
    drafts: list[Draft]


def build_plan(charity, content: bytes, filename: str, mapping: list | None, round_: AssessmentRound | None) -> Plan:
    table = reader.read_table(content, filename)
    chosen, guessed = resolve_mapping(mapping, table.header, spec.FIELDS)
    drafts = _drafts(table, chosen)
    _resolve_households(charity, round_, drafts)
    return Plan(table, chosen, guessed, drafts)


def _columns(plan: Plan, viewer: Viewer) -> list[dict]:
    def hides(key: str | None, _guess: str | None) -> bool:
        return key in spec.SENSITIVE_KEYS and not viewer.sensitive

    return columns_out(plan.table, plan.mapping, plan.guessed, hides)


def _draft_out(draft: Draft, viewer: Viewer, outcome: dict | None = None) -> dict:
    return {
        "ref": draft.ref,
        "rows": draft.rows,
        "members": len(draft.members),
        "head_name": draft.data.get("head_full_name", "") if viewer.sensitive else "",
        "existing_household": draft.household_id is not None,
        "skip": draft.skip,
        "errors": draft.errors,
        "warnings": draft.warnings,
        **(outcome or {}),
    }


def _required_missing(mapping) -> list[str]:
    return [] if "household_ref" in columns_of(mapping) else ["household_ref"]


def preview_sync(charity, viewer: Viewer, content: bytes, filename: str, mapping: list | None, round_id) -> dict:
    round_ = services.round_or_404(charity, round_id) if round_id else None
    plan = build_plan(charity, content, filename, mapping, round_)
    if round_id:
        for draft in plan.drafts:
            if draft.ref and not draft.errors and not draft.skip:
                _validated(round_id, draft)
    return {
        "file_name": filename,
        "columns": _columns(plan, viewer),
        "fields": [
            {"key": f.key, "required": f.required, "sensitive": f.key in spec.SENSITIVE_KEYS} for f in spec.FIELDS
        ],
        "missing_required": _required_missing(plan.mapping),
        "households": [_draft_out(d, viewer) for d in plan.drafts],
        "summary": _summary(plan.drafts),
    }


def _summary(drafts: list[Draft], outcomes: list[dict] | None = None) -> dict:
    out = {
        "households": len(drafts),
        "rows": sum(len(d.rows) for d in drafts),
        "people": sum(len(d.members) for d in drafts),
        "errors": sum(1 for d in drafts if d.errors),
        "skipped": sum(1 for d in drafts if d.skip),
        "existing_households": sum(1 for d in drafts if d.household_id is not None and not d.skip),
    }
    if outcomes is not None:
        out["created"] = sum(1 for o in outcomes if o.get("result") == "created")
        out["failed"] = sum(1 for o in outcomes if o.get("result") == "failed")
        out["review"] = sum(o.get("review", 0) for o in outcomes)
    return out


def commit_sync(charity, user, viewer: Viewer, content: bytes, filename: str, mapping, round_id, dry_run: bool) -> dict:
    created: dict[str, list] = defaultdict(list)

    def remember(kind, object_id):
        created[kind].append(str(object_id))

    outcomes: list[dict] = []
    with change_context.nested(source=change_context.Source.IMPORT, label=HISTORY_LABEL) as ctx:
        with transaction.atomic():
            # The round first, before the plan reads what is already imported: a second commit of the same file waits
            # here, then skips what the first one wrote.
            round_ = AssessmentRound.objects.select_for_update().filter(charity=charity, id=round_id).first()
            if round_ is None:
                raise HTTPException(status_code=404, detail="error.assessments.round_not_found")
            plan = build_plan(charity, content, filename, mapping, round_)
            if _required_missing(plan.mapping):
                raise reader.TableError("error.import.required_fields_missing")
            for draft in plan.drafts:
                outcomes.append(_commit_one(charity, user, viewer, round_, draft, remember))
            batch = None
            if dry_run:
                transaction.set_rollback(True)
            elif created.get("assessment"):
                batch = AssessmentImport.objects.create(
                    charity=charity,
                    round=round_,
                    file_name=(filename or "")[:255],
                    status=(
                        AssessmentImport.Status.PARTIAL
                        if any(o["result"] == "failed" for o in outcomes)
                        else AssessmentImport.Status.COMPLETED
                    ),
                    households_created=created.get("household", []),
                    beneficiaries_created=created.get("beneficiary", []),
                    assessments_created=created.get("assessment", []),
                    row_count=len(plan.table.rows),
                    error_count=sum(1 for o in outcomes if o["result"] == "failed"),
                    request_id=ctx.request_id,
                    created_by=user,
                )
    return {
        "dry_run": dry_run,
        "import_id": batch.id if batch else None,
        "request_id": ctx.request_id if batch else None,
        "summary": _summary(plan.drafts, outcomes),
        "households": [_draft_out(d, viewer, o) for d, o in zip(plan.drafts, outcomes, strict=True)],
    }


def _commit_one(charity, user, viewer: Viewer, round_, draft: Draft, remember) -> dict:
    if draft.skip:
        return {"result": "skipped"}
    if draft.errors or not draft.ref:
        return {"result": "failed"}
    payload = _validated(round_.id, draft)
    if payload is None:
        return {"result": "failed"}
    try:
        with transaction.atomic():
            assessment = services.save_assessment_sync(
                charity, user, payload, source="import", check_stale=False, on_created=remember
            )
    except HTTPException as exc:
        draft.problem(draft.rows[0], "_row", str(exc.detail).rsplit(".", 1)[-1])
        return {"result": "failed"}
    if assessment.possible_duplicate_ids:
        draft.problem(draft.rows[0], "household_ref", "possible_duplicate_household", warning=True)
    review = services.waiting_count(assessment, viewer)
    return {"result": "created", "code": assessment.code, "assessment_id": str(assessment.id), "review": review}


# ── list + rollback ──


def list_imports_sync(charity) -> list[dict]:
    return [
        {
            "id": b.id,
            "round_id": b.round_id,
            "round_code": b.round.code_prefix if b.round else "",
            "file_name": b.file_name,
            "status": b.status,
            "households": len(b.households_created),
            "people": len(b.beneficiaries_created),
            "assessments": len(b.assessments_created),
            "row_count": b.row_count,
            "error_count": b.error_count,
            "created_at": b.created_at,
            "rolled_back_at": b.rolled_back_at,
        }
        for b in AssessmentImport.objects.filter(charity=charity).select_related("round")[:100]
    ]


# How an orphan-module blocker is named to someone the orphan shield hides children from (and the sealed protection
# track to everyone): "this household has an orphan file" is orphan-module data (`apps.orphans.shield.hides_blocker`).
NEUTRAL_BLOCKER = "linked_records"


def _outside(objects: list, own: dict[str, set], *, sees_children: bool = False) -> dict[str, int]:
    """Records outside the import that deleting `objects` would delete, detach or be refused by, by model."""
    if not objects:
        return {}
    collector = Collector(using=router.db_for_write(type(objects[0])))
    found: dict[str, int] = defaultdict(int)
    try:
        collector.collect(objects)
    except (ProtectedError, RestrictedError) as refused:
        # Rows that PROTECT these (a later version of an imported household) or RESTRICT them (a child's orphan file):
        # they block, and the rollback is refused whatever else depends on them.
        blocking = refused.protected_objects if isinstance(refused, ProtectedError) else refused.restricted_objects
        for obj in blocking:
            label = obj._meta.label
            found[label] += str(obj.pk) not in own.get(label, set())
        return _named(found, sees_children)
    for model, instances in collector.data.items():
        label = model._meta.label
        found[label] += sum(1 for obj in instances if str(obj.pk) not in own.get(label, set()))
    for queryset in collector.fast_deletes:
        label = queryset.model._meta.label
        found[label] += queryset.exclude(pk__in=list(own.get(label, set()))).count()
    for (fk_field, _value), groups in collector.field_updates.items():
        label = fk_field.model._meta.label
        if not shield.blocks_when_detached(label):
            # The orphan score and a reassessment visit only lose their link to the version (the score is
            # recomputed after commit); a sealed protection record is detached and never named.
            continue
        for group in groups:
            pks = (
                [obj.pk for obj in group]
                if isinstance(group, list | set | tuple)
                else list(group.values_list("pk", flat=True))
            )
            found[label] += sum(1 for pk in pks if str(pk) not in own.get(label, set()))
    return _named(found, sees_children)


def _named(found: dict[str, int], sees_children: bool) -> dict[str, int]:
    named: dict[str, int] = defaultdict(int)
    for label, n in found.items():
        if n:
            named[NEUTRAL_BLOCKER if shield.hides_blocker(label, sees_children) else label] += n
    return dict(named)


# What an import created, by history label (`AssessmentImport` field).
_CREATED = (
    ("beneficiaries.BeneficiaryHousehold", "households_created"),
    ("beneficiaries.Beneficiary", "beneficiaries_created"),
    ("assessments.HouseholdAssessment", "assessments_created"),
)


def _lock_round_and_households(charity, batch: AssessmentImport) -> None:
    """The round, then the import's households (a save's order: round → household), before the blockers are looked
    at: a save running now finishes first or waits for the rollback, never lands between the check and the delete."""
    if batch.round_id:
        AssessmentRound.objects.select_for_update().filter(id=batch.round_id).first()
    household_ids = {
        *batch.households_created,
        *(
            str(pk)
            for pk in HouseholdAssessment.objects.filter(charity=charity, id__in=batch.assessments_created).values_list(
                "household_id", flat=True
            )
        ),
    }
    list(
        BeneficiaryHousehold.objects.select_for_update()
        .filter(charity=charity, id__in=household_ids)
        .order_by("id")
        .values_list("id", flat=True)
    )


def _changed_outside_the_import(charity, batch: AssessmentImport) -> int:
    """Change-history entries of the imported households, people and versions written outside the import's own
    request (a staff edit, a later version moving `is_latest`): work the rollback would throw away. Undone entries
    and undos do not count, nor a delete (nothing of it is left to lose)."""
    which = Q()
    for label, attr in _CREATED:
        if ids := getattr(batch, attr):
            which |= Q(model_label=label, object_id__in=ids)
    if not which:
        return 0
    entries = ChangeLog.objects.filter(
        which, charity=charity, reverted_at__isnull=True, revert_of__isnull=True
    ).exclude(action=ChangeLog.Action.DELETE)
    return entries.exclude(request_id=batch.request_id).count()


def rollback_sync(charity, user, import_id) -> dict:
    with transaction.atomic():
        batch = AssessmentImport.objects.select_for_update().filter(charity=charity, id=import_id).first()
        if batch is None:
            raise HTTPException(status_code=404, detail="error.assessments.import_not_found")
        if batch.status == AssessmentImport.Status.ROLLED_BACK:
            raise HTTPException(status_code=409, detail="error.import.already_rolled_back")
        _lock_round_and_households(charity, batch)
        assessments = list(HouseholdAssessment.objects.filter(charity=charity, id__in=batch.assessments_created))
        people = list(Beneficiary.objects.filter(charity=charity, id__in=batch.beneficiaries_created))
        households = list(BeneficiaryHousehold.objects.filter(charity=charity, id__in=batch.households_created))
        member_rows = set(
            str(pk) for pk in AssessmentMember.objects.filter(assessment__in=assessments).values_list("pk", flat=True)
        )
        access_logs = {
            str(pk)
            for pk in AssessmentAccessLog.objects.filter(assessment__in=assessments).values_list("pk", flat=True)
        }
        own = {
            "assessments.HouseholdAssessment": {str(a.pk) for a in assessments},
            "assessments.AssessmentMember": member_rows,
            "beneficiaries.Beneficiary": {str(p.pk) for p in people},
            "beneficiaries.BeneficiaryHousehold": {str(h.pk) for h in households},
            "assessments.AssessmentAccessLog": access_logs,
        }
        touched_households = {a.household_id for a in assessments} - {h.id for h in households}
        blockers: dict[str, int] = defaultdict(int)
        changed = _changed_outside_the_import(charity, batch)
        if changed:
            blockers["history.ChangeLog"] = changed
        # Deleted in this order, each group checked right before its delete: the versions go first because they
        # PROTECT their household. Once something blocks, nothing more is deleted, and the 409 below rolls back what
        # was (signature files go only after a commit, apps/files/stored_files.py).
        sees_children = shield.sees_orphan_children(user, charity)
        for group in (assessments, people, households):
            for label, n in _outside(group, own, sees_children=sees_children).items():
                blockers[label] += n
            if group and not blockers:
                type(group[0]).objects.filter(pk__in=[obj.pk for obj in group]).delete()
        if blockers:
            raise HTTPException(
                status_code=409,
                detail={"code": "error.assessments.rollback_blocked", "blockers": dict(blockers)},
            )
        # An existing household the import added a version to gets its newest remaining version back as latest.
        for household_id in touched_households:
            newest = HouseholdAssessment.objects.filter(household_id=household_id).order_by("-version").first()
            if newest is not None and not newest.is_latest:
                newest.is_latest = True
                newest.save(update_fields=["is_latest"])
        batch.status = AssessmentImport.Status.ROLLED_BACK
        batch.rolled_back_at = timezone.now()
        batch.rolled_back_by = user
        batch.save(update_fields=["status", "rolled_back_at", "rolled_back_by"])
    return {
        "id": batch.id,
        "assessments": len(assessments),
        "people": len(people),
        "households": len(households),
    }


def template_bytes() -> bytes:
    headers = [header for header, _, _ in spec.TEMPLATE_COLUMNS]
    first = [value for _, value, _ in spec.TEMPLATE_COLUMNS]
    notes = [spec.TEMPLATE_NOTES_INTRO, *((header, note) for header, _, note in spec.TEMPLATE_COLUMNS if note)]
    return build_template(
        sheet_title="Household assessment",
        headers=headers,
        examples=[first, *(list(row) for row in spec.TEMPLATE_SECOND_ROWS)],
        notes_title="Notes",
        notes=notes,
    )
