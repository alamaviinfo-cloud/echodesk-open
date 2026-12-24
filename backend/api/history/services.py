"""Reading the change history: filters, paging, and entries shaped for the UI."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID

from django.db.models import Q
from django.utils import timezone

from api.history.access import Reverter, founds_organization, hidden_models_sync
from apps.history.models import ChangeLog
from apps.history.registry import QUIET, TRACKED, generic_write_allowed, spec_for_label
from apps.history.values import tracked_fields
from apps.orphans import shield

MAX_LIMIT = 100
TRACKED_MODELS = [spec.model for spec in TRACKED]


@dataclass
class HistoryFilters:
    root_model: str | None = None
    root_id: str | None = None
    model: str | None = None
    object_id: str | None = None
    actor_id: UUID | None = None
    mine: bool = False
    source: str | None = None
    module: str | None = None
    action: str | None = None
    request_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    q: str | None = None


def _day_start(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min))


def _kind_name(label: str) -> str:
    """What a record is ("survey collector"), for one that has no name of its own or one the history does not keep."""
    spec = spec_for_label(label)
    return str(spec.model_class._meta.verbose_name) if spec is not None else ""


def _unseen_q(label: str, seen) -> Q:
    """Rows of (or filed under) a record of this model that is not among `seen`; a deleted record is not."""
    ids = [str(pk) for pk in seen.values_list("id", flat=True)]
    return (Q(model_label=label) & ~Q(object_id__in=ids)) | (Q(root_model=label) & ~Q(root_id__in=ids))


def _hidden_file_rows_q(charity, user) -> Q:
    """History rows of files and folders the person may not see in Files (`api/files/access.py`): a row names the
    file and keeps its notes and tags, so `history.view_all` never opens another module's document, a sensitive file or
    a child's file that Files keeps from them."""
    from api.files import access as file_access
    from apps.files.models import CharityFile

    reader = file_access.reader_sync(user, charity)
    files = CharityFile.objects.filter(charity=charity)  # softly deleted ones too: their rows still name them
    if not shield.sees_orphan_children(user, charity):
        files = shield.without_children(files, prefix="beneficiary__")
    refused = _unseen_q("files.CharityFile", file_access.visible_files(reader, files))
    return refused if reader.files_module else refused | Q(model_label="files.FileFolder")


def _hidden_task_rows_q(charity, user) -> Q | None:
    """History rows of the boards and tasks the person does not see (`api/tasks/access.py`): a row names the task and
    keeps its notes. Like the hidden files' rows they are missing from every list and there is no undo of them."""
    from api.tasks.access import TaskViewer

    viewer = TaskViewer(charity, user)
    if viewer.sees_all:
        return None
    return _unseen_q("tasks.TaskBoard", viewer.boards()) | _unseen_q("tasks.Task", viewer.tasks())


def hidden_rows_q(charity, user) -> Q:
    """Every row kept from the person whatever their history rights."""
    return (
        ~Q(model_label__in=TRACKED_MODELS)
        | _hidden_file_rows_q(charity, user)
        | (_hidden_task_rows_q(charity, user) or Q())
    )


def filtered_sync(charity, filters: HistoryFilters, user):
    # A child with an orphan file and the rows filed under it stay out (apps/orphans/shield.py).
    qs = shield.history_visible(ChangeLog.objects.filter(charity=charity), charity, user)
    hidden = hidden_models_sync(user, charity)
    if hidden:
        qs = qs.exclude(model_label__in=hidden)
    qs = qs.exclude(hidden_rows_q(charity, user))
    if filters.root_model and filters.root_id:
        qs = qs.filter(root_model=filters.root_model, root_id=filters.root_id)
    if filters.model:
        qs = qs.filter(model_label=filters.model)
    if filters.object_id:
        qs = qs.filter(object_id=filters.object_id)
    if filters.mine:
        qs = qs.filter(actor=user)
    elif filters.actor_id:
        qs = qs.filter(actor_id=filters.actor_id)
    for name in ("source", "module", "action", "request_id"):
        value = getattr(filters, name)
        if value:
            qs = qs.filter(**{name: value})
    if filters.date_from:
        qs = qs.filter(created_at__gte=_day_start(filters.date_from))
    if filters.date_to:
        qs = qs.filter(created_at__lt=_day_start(filters.date_to) + timedelta(days=1))
    if filters.q:
        qs = qs.filter(Q(object_repr__icontains=filters.q) | Q(root_repr__icontains=filters.q))
    return qs


def list_page_sync(charity, filters: HistoryFilters, user, *, limit: int, offset: int) -> dict:
    limit = max(1, min(limit, MAX_LIMIT))
    rows = list(
        filtered_sync(charity, filters, user)
        .select_related("actor", "reverted_by")
        .order_by("-created_at", "-id")[offset : offset + limit + 1]
    )
    reverter = Reverter(user, charity)
    page = rows[:limit]
    closed = closed_ids(charity, user)
    return {"results": [entry_out(row, reverter, closed=closed) for row in page], "has_more": len(rows) > limit}


def _actor(user) -> dict | None:
    if user is None:
        return None
    return {"id": user.id, "name": user.full_name or user.email}


def _record_fields(entry) -> list[dict]:
    """A created or deleted record's values, minus ids and empties, as old/new pairs."""
    spec = spec_for_label(entry.model_label)
    fields = tracked_fields(spec.model_class) if spec else []
    # Ids, ordering and creation stamps say nothing about what the record was.
    noise = {f.name for f in fields if f.is_relation or getattr(f, "auto_now_add", False)} | QUIET
    values = entry.snapshot or {}
    created = entry.action == ChangeLog.Action.CREATE
    return [
        {"field": name, "old": None if created else value, "new": value if created else None}
        for name, value in values.items()
        if name not in noise and value not in (None, "", [], {})
    ]


def entry_changes(entry) -> list[dict]:
    if entry.changes:
        return [{"field": name, **change} for name, change in entry.changes.items()]
    if entry.snapshot is not None:
        return _record_fields(entry)
    return []


def closed_ids(charity, user) -> set[str]:
    """The children with an orphan file the person may not see, as the history writes ids."""
    from apps.orphans.models import OrphanFile

    if shield.sees_orphan_children(user, charity):
        return set()
    return {str(pk) for pk in OrphanFile.objects.filter(charity=charity).values_list("child_id", flat=True)}


def strings_in(value) -> set[str]:
    if isinstance(value, dict | list):
        return set().union(*map(strings_in, value.values() if isinstance(value, dict) else value))
    return {value} if isinstance(value, str) else set()


def _without_closed(changes: list[dict], hidden: list[str], closed: set[str]) -> tuple[list[dict], list[str]]:
    """A record tied to a child the reader may not see: the row says the field changed, not between what."""
    named = {c["field"] for c in changes if closed & strings_in([c.get("old"), c.get("new")])}
    return [c for c in changes if c["field"] not in named], sorted({*hidden, *named})


def _without_withheld(entry, changes: list[dict], hidden: list[str]) -> tuple[list[dict], list[str]]:
    """The registry's `withheld` fields: the row says that they changed, not to what."""
    spec = spec_for_label(entry.model_label)
    withheld = {c["field"] for c in changes} & set(spec.withheld if spec else ())
    return [c for c in changes if c["field"] not in withheld], sorted({*hidden, *withheld})


def entry_out(entry, reverter: Reverter, *, closed: set[str]) -> dict:
    changes, hidden = _without_closed(entry_changes(entry), entry.hidden_fields or [], closed)
    changes, hidden = _without_withheld(entry, changes, hidden)
    # No undo is offered for a change that names such a child: it would be refused (`revert._ensure_children_seen`).
    names_child = bool(closed & strings_in(entry.changes))
    return {
        "id": entry.id,
        "created_at": entry.created_at,
        "actor": _actor(entry.actor),
        "source": entry.source,
        "label": entry.label,
        "request_id": entry.request_id,
        "module": entry.module,
        "model": entry.model_label,
        "object_id": entry.object_id,
        "object_repr": entry.object_repr or _kind_name(entry.model_label),
        "action": entry.action,
        "soft": entry.soft,
        "changes": changes,
        "hidden_fields": hidden,
        "root": {
            "model": entry.root_model,
            "id": entry.root_id,
            "repr": entry.root_repr or _kind_name(entry.root_model),
        },
        "revertable": entry.revertable and generic_write_allowed(entry.model_label) and not founds_organization(entry),
        "can_revert": reverter.may_revert(entry) and not names_child and not founds_organization(entry),
        "reverted_at": entry.reverted_at,
        "reverted_by": _actor(entry.reverted_by),
        "revert_of": entry.revert_of_id,
    }
