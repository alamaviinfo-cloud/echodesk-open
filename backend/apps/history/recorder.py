"""Model signals → ChangeLog rows.

pre_save reads the row as it is in the database, post_save compares and writes
one entry with only the fields that changed. pre_delete keeps the row's public fields
(so it can be restored) and locates its charity/root while the parents still exist.
Bulk writes (`bulk_create`, `queryset.update`) bypass signals; code that must
be undoable saves rows one by one.
"""

import logging

from django.db.models.signals import post_delete, post_save, pre_delete, pre_save

from apps.history import context
from apps.history.models import ChangeLog
from apps.history.registry import (
    QUIET,
    Tracked,
    check_registry,
    label_lookups,
    record_label,
    root_model_label,
    spec_for,
    tracked_models,
)
from apps.history.values import instance_values, row_values, tracked_fields

logger = logging.getLogger(__name__)

# Charities being deleted: their cascade isn't history, and its rows would point at a deleted charity.
_deleting_charities: set[str] = set()


def connect() -> None:
    from apps.tenants.models import Charity

    check_registry()
    for model in tracked_models():
        uid = model._meta.label
        pre_save.connect(_before_save, sender=model, dispatch_uid=f"history-pre-save-{uid}")
        post_save.connect(_after_save, sender=model, dispatch_uid=f"history-post-save-{uid}")
        pre_delete.connect(_before_delete, sender=model, dispatch_uid=f"history-pre-delete-{uid}")
        post_delete.connect(_after_delete, sender=model, dispatch_uid=f"history-post-delete-{uid}")
    pre_delete.connect(_charity_deleting, sender=Charity, dispatch_uid="history-charity-deleting")
    post_delete.connect(_charity_deleted, sender=Charity, dispatch_uid="history-charity-deleted")


def _charity_deleting(sender, instance, **kwargs):
    _deleting_charities.add(str(instance.pk))


def _charity_deleted(sender, instance, **kwargs):
    _deleting_charities.discard(str(instance.pk))


# ── save ────────────────────────────────────────────────────────────────────


def _before_save(sender, instance, raw=False, **kwargs):
    if raw:
        return
    instance._history_before = None if instance._state.adding else row_values(sender, instance.pk)


def _after_save(sender, instance, created=False, raw=False, update_fields=None, **kwargs):
    if raw:
        return
    spec = spec_for(sender)
    before = instance.__dict__.pop("_history_before", None)
    if created or before is None:
        _write(spec, instance, ChangeLog.Action.CREATE, snapshot=_public(spec, instance_values(instance)))
        return
    after = instance_values(instance, only=set(update_fields) if update_fields else None)
    changed = {name for name, value in after.items() if before.get(name) != value}
    if not changed - QUIET - spec.quiet:
        return
    action, soft = ChangeLog.Action.UPDATE, False
    if "is_deleted" in changed:
        soft = True
        action = ChangeLog.Action.DELETE if after["is_deleted"] else ChangeLog.Action.RESTORE
    hidden = sorted(changed & set(spec.sensitive))
    changes = {
        name: {"old": before.get(name), "new": after[name]} for name in sorted(changed) if name not in spec.sensitive
    }
    _add_reference_labels(sender, changes)
    _write(spec, instance, action, soft=soft, changes=changes, hidden=hidden)


# ── delete ──────────────────────────────────────────────────────────────────


def _before_delete(sender, instance, **kwargs):
    spec = spec_for(sender)
    instance._history_deleted = (row_values(sender, instance.pk), _locate(spec, instance))


def _after_delete(sender, instance, **kwargs):
    stashed = instance.__dict__.pop("_history_deleted", None)
    if stashed is None:
        return
    spec = spec_for(sender)
    row, location = stashed
    snapshot = _public(spec, row or instance_values(instance))
    _write(spec, instance, ChangeLog.Action.DELETE, snapshot=snapshot, location=location)


# ── writing ─────────────────────────────────────────────────────────────────


def _public(spec: Tracked, values: dict) -> dict:
    return {name: value for name, value in values.items() if name not in spec.sensitive}


def _locate(spec: Tracked, instance) -> tuple | None:
    """(charity_id, root_model, root_id, root_repr), or None when the record has no charity."""
    lookup = spec.charity_lookup()
    model = type(instance)
    if not spec.root:
        charity_id = instance.pk if lookup == "id" else getattr(instance, f"{lookup}_id", None)
        if charity_id is None and lookup not in ("charity", "id"):
            charity_id = model._base_manager.filter(pk=instance.pk).values_list(lookup, flat=True).first()
        return (charity_id, model._meta.label, str(instance.pk), record_label(instance)) if charity_id else None

    root_model = spec.model_class
    for part in spec.root.split("__"):
        root_model = root_model._meta.get_field(part).related_model
    label_paths = [f"{spec.root}__{name}" for name in label_lookups(root_model)]
    row = model._base_manager.filter(pk=instance.pk).values_list(lookup, spec.root, *label_paths).first()
    if row is None or row[0] is None:
        return None
    charity_id, root_id, *label_parts = row
    if root_id is None:  # an optional parent that isn't set: the record stands on its own
        return (charity_id, model._meta.label, str(instance.pk), record_label(instance))
    root_repr = " ".join(str(p) for p in label_parts if p).strip()[:255]
    return (charity_id, root_model_label(spec), str(root_id), root_repr)


def _add_reference_labels(model, changes: dict) -> None:
    """Name the records a changed foreign key points at, so the history doesn't show bare ids."""
    fields = {f.name: f for f in tracked_fields(model) if f.is_relation}
    for name, change in changes.items():
        field = fields.get(name)
        if field is None or not label_lookups(field.related_model):
            continue
        ids = [v for v in (change["old"], change["new"]) if v]
        lookups = label_lookups(field.related_model)
        rows = field.related_model._base_manager.filter(pk__in=ids).values_list("pk", *lookups)
        labels = {str(pk): " ".join(str(p) for p in parts if p) for pk, *parts in rows}
        change["old_label"] = labels.get(change["old"] or "", "")
        change["new_label"] = labels.get(change["new"] or "", "")


def _write(spec, instance, action, *, soft=False, changes=None, snapshot=None, hidden=(), location=None):
    try:
        location = location or _locate(spec, instance)
    except Exception:
        logger.exception("history: could not locate %s %s", spec.model, instance.pk)
        return
    if location is None:
        return  # a shared row (a currency of the global list) belongs to no organization
    charity_id, root_model, root_id, root_repr = location
    if str(charity_id) in _deleting_charities:
        return
    ctx = context.current()
    revertable = spec.revertable and (spec.restorable or soft or action != ChangeLog.Action.DELETE)
    if action == ChangeLog.Action.UPDATE and not changes:
        revertable = False  # only sensitive fields changed: nothing we kept to go back to
    if action == ChangeLog.Action.UPDATE and spec.own_route & {*(changes or {}), *hidden}:
        revertable = False  # undoing the rest alone would leave the record between two states
    ChangeLog.objects.create(
        charity_id=charity_id,
        actor_id=ctx.actor_id,
        source=ctx.source,
        label=ctx.label[:100],
        request_id=ctx.request_id,
        module=spec.module,
        model_label=spec.model,
        object_id=str(instance.pk),
        object_repr=record_label(instance) or "",
        action=action,
        soft=soft,
        changes=changes or {},
        snapshot=snapshot,
        hidden_fields=list(hidden),
        root_model=root_model,
        root_id=root_id,
        root_repr=root_repr,
        revertable=revertable,
        revert_of_id=ctx.reverting_entry_id,
    )
