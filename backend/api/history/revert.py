"""Undo: put a record back the way an entry found it.

- update / soft delete / restore → the changed fields get their old values;
- create → the record is removed (soft-deleted when the model supports it);
- delete → the record is recreated from its snapshot, same id.

If the record changed again after the entry, undoing would also throw those
later changes away: that is a conflict, done only with `force`. Undo writes
its own history entries (source "revert"), so an undo can itself be undone.
A whole request (an import, a cascade delete) is undone newest
first in one transaction.
"""

import uuid

from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.utils import timezone

from api.beneficiaries.privacy import handles_feedback_sync
from api.history.access import Reverter, founds_organization
from api.history.services import closed_ids, hidden_rows_q, strings_in
from apps.beneficiaries.models import BeneficiaryFeedback
from apps.history import context
from apps.history.models import ChangeLog
from apps.history.registry import generic_write_allowed, spec_for_label
from apps.history.values import from_json, row_values
from apps.modules import gate
from apps.orphans import shield


class RevertProblem(Exception):
    def __init__(self, code: str, status: int = 409):
        super().__init__(code)
        self.code = code
        self.status = status


def _model_of(entry):
    if not generic_write_allowed(entry.model_label):
        raise RevertProblem("error.history.not_revertable")
    spec = spec_for_label(entry.model_label)
    # `revertable` is also re-read from the registry: entries recorded before a model became
    # non-revertable must not be undone either.
    if spec is None or not spec.revertable:
        raise RevertProblem("error.history.not_revertable")
    return spec.model_class


# ── Business guards: undo writes rows directly, so models with workflow rules check them here ──


def _guard_household(entry, model) -> None:
    """A household with assessment versions keeps them (append-only, `on_delete=PROTECT`): undoing its
    creation is refused like its delete route refuses (409), never a cascade or a 500."""
    from apps.assessments.models import HouseholdAssessment

    if (
        entry.action == ChangeLog.Action.CREATE
        and HouseholdAssessment.objects.filter(household_id=entry.object_id).exists()
    ):
        raise RevertProblem("error.beneficiaries.household_has_assessments")


def _guard_file_storage(entry, model) -> None:
    """The bytes are not in the history: an old path may point at nothing."""
    if "file" in (entry.changes or {}):
        raise RevertProblem("error.history.not_revertable")


def _guard_organization(entry, model) -> None:
    """Refuses a whole request with such an entry too, so nothing of a new organization is undone halfway."""
    if founds_organization(entry):
        raise RevertProblem("error.history.not_revertable")


_GUARDS = {
    "tenants.Charity": _guard_organization,
    "files.CharityFile": _guard_file_storage,
    "beneficiaries.BeneficiaryHousehold": _guard_household,
}


def _ensure_children_seen(entry, user, charity) -> None:
    """An undo ties no record to a child whoever undoes it may not see, as no save does. The answer is that of a
    missing entry; the list withholds the field and offers no undo."""
    named = strings_in(entry.changes) | strings_in(entry.snapshot)
    if named & closed_ids(charity, user):
        raise RevertProblem("error.history.not_found", 404)


def _ensure_complaint_open(entry, user, charity) -> None:
    """A sensitive complaint is changed only by who may read it, through an undo too."""
    if entry.model_label != "beneficiaries.BeneficiaryFeedback" or handles_feedback_sync(user, charity):
        return
    if BeneficiaryFeedback.objects.filter(pk=entry.object_id, is_sensitive=True).exists():
        raise RevertProblem("error.history.not_revertable")


def _later_changes_exist(entry) -> bool:
    return (
        ChangeLog.objects.filter(
            charity_id=entry.charity_id,
            model_label=entry.model_label,
            object_id=entry.object_id,
            created_at__gt=entry.created_at,
            reverted_at__isnull=True,
        )
        .exclude(request_id=entry.request_id)
        .exclude(revert_of__isnull=False)
        .exists()
    )


def _restore_fields(entry, model, force: bool) -> list[str]:
    obj = model._base_manager.filter(pk=entry.object_id).first()
    if obj is None:
        raise RevertProblem("error.history.record_gone")
    current = row_values(model, obj.pk) or {}
    if not force and any(current.get(name) != change["new"] for name, change in entry.changes.items()):
        raise RevertProblem("error.history.conflict")
    fields = []
    for name, change in entry.changes.items():
        field = model._meta.get_field(name)
        setattr(obj, field.attname, from_json(field, change["old"]))
        fields.append(name)
    fields += [f.name for f in model._meta.concrete_fields if getattr(f, "auto_now", False)]
    obj.save(update_fields=fields)
    return []


def _undo_create(entry, model, force: bool) -> list[str]:
    obj = model._base_manager.filter(pk=entry.object_id).first()
    if obj is None:
        return []  # already gone
    if not force and _later_changes_exist(entry):
        raise RevertProblem("error.history.conflict")
    if any(f.name == "is_deleted" for f in model._meta.concrete_fields):
        obj.is_deleted = True
        obj.save()
    else:
        obj.delete()
    return []


def _recreate(entry, model) -> list[str]:
    if model._base_manager.filter(pk=entry.object_id).exists():
        raise RevertProblem("error.history.already_restored")
    snapshot = entry.snapshot or {}
    obj = model(pk=model._meta.pk.to_python(entry.object_id))
    kept_created = {}
    for name, value in snapshot.items():
        field = model._meta.get_field(name)
        if getattr(field, "auto_now_add", False):
            kept_created[field.attname] = from_json(field, value)
            continue
        setattr(obj, field.attname, from_json(field, value))
    obj.save(force_insert=True)
    if kept_created:
        # auto_now_add stamps "now" on insert; the record keeps its real creation time.
        model._base_manager.filter(pk=obj.pk).update(**kept_created)
    spec = spec_for_label(entry.model_label)
    return [name for name in spec.sensitive if name not in snapshot]


def _apply(entry, user, charity, force: bool) -> list[str]:
    model = _model_of(entry)
    guard = _GUARDS.get(entry.model_label)
    if guard is not None:
        guard(entry, model)
    _ensure_children_seen(entry, user, charity)
    _ensure_complaint_open(entry, user, charity)
    lost = _apply_change(entry, model, force)
    if entry.model_label == "tenants.Charity":
        # The undone change may have switched a module.
        transaction.on_commit(lambda: gate.invalidate(entry.charity_id))
    return lost


def _apply_change(entry, model, force: bool) -> list[str]:
    if entry.changes and (entry.action != ChangeLog.Action.DELETE or entry.soft):
        return _restore_fields(entry, model, force)
    if entry.action == ChangeLog.Action.CREATE:
        return _undo_create(entry, model, force)
    if entry.action == ChangeLog.Action.DELETE:
        return _recreate(entry, model)
    raise RevertProblem("error.history.not_revertable")


def _restricted_code(exc: RestrictedError, user, charity) -> str:
    neutral = "error.history.revert_conflict"
    if not any(obj._meta.label == "orphans.OrphanFile" for obj in exc.restricted_objects):
        return neutral
    return shield.in_use_code(shield.sees_orphan_children(user, charity), neutral)


def _apply_all(allowed: list, user, charity, force: bool, request_id) -> list[str]:
    """Every allowed entry undone in one transaction (all or nothing)."""
    lost: list[str] = []
    try:
        with transaction.atomic():
            for entry in allowed:
                with context.nested(
                    actor_id=user.id,
                    source=context.Source.REVERT,
                    label=entry.label or entry.source,
                    reverting_entry_id=entry.id,
                    request_id=request_id,
                ):
                    lost += _apply(entry, user, charity, force)
            ChangeLog.objects.filter(id__in=[e.id for e in allowed]).update(
                reverted_at=timezone.now(), reverted_by=user
            )
    except RestrictedError as exc:
        # Before IntegrityError (its parent class, whose message says "foreign keys" too): undoing a creation would
        # delete a row another record keeps, such as a child or a household with an orphan file; that record is closed
        # in its own module first.
        raise RevertProblem(_restricted_code(exc, user, charity)) from exc
    except IntegrityError as exc:
        # The parent is gone (FK) or the old values clash with another record now (unique).
        code = "error.history.parent_missing" if "FOREIGN KEY" in str(exc).upper() else "error.history.revert_conflict"
        raise RevertProblem(code) from exc
    return lost


def _run(entries: list, user, charity, *, force: bool, withheld: int = 0) -> dict:
    """`withheld`: the request's rows of files the person does not see, counted as skipped."""
    reverter = Reverter(user, charity)
    allowed = [e for e in entries if reverter.may_revert(e)]
    if not allowed:
        blocked = any(e.revertable and generic_write_allowed(e.model_label) and not e.reverted_at for e in entries)
        raise RevertProblem(
            "error.auth.permission_denied" if blocked else "error.history.not_revertable", 403 if blocked else 409
        )
    request_id = uuid.uuid4()
    lost = _apply_all(allowed, user, charity, force, request_id)
    return {
        "reverted": len(allowed),
        "skipped": len(entries) - len(allowed) + withheld,
        "lost_fields": sorted(set(lost)),
    }


def _split_hidden(rows, charity, user) -> tuple:
    """(rows the person may undo, how many were left out): the row of a file, folder, board or task they do
    not see is not theirs to undo (the history list's own rule, `hidden_rows_q`)."""
    refused = hidden_rows_q(charity, user)
    return rows.exclude(refused), rows.filter(refused).count()


def revert_entry_sync(charity, entry_id, user, *, force: bool) -> dict:
    # A child's rows, and a file's the person does not see, are a missing entry: no undo of its record from here.
    rows, _withheld = _split_hidden(
        shield.history_visible(ChangeLog.objects.filter(charity=charity, id=entry_id), charity, user), charity, user
    )
    entry = rows.first()
    if entry is None:
        raise RevertProblem("error.history.not_found", 404)
    if entry.reverted_at:
        raise RevertProblem("error.history.already_reverted")
    return _run([entry], user, charity, force=force)


def revert_request_sync(charity, request_id, user, *, force: bool) -> dict:
    rows = shield.history_visible(
        ChangeLog.objects.filter(charity=charity, request_id=request_id, reverted_at__isnull=True), charity, user
    )
    # A request's rows of files the person does not see stay as they are and count as skipped (the rest is undone).
    rows, withheld = _split_hidden(rows, charity, user)
    entries = list(rows.order_by("-created_at", "-id"))
    if not entries:
        raise RevertProblem("error.history.not_found", 404)
    return _run(entries, user, charity, force=force, withheld=withheld)
