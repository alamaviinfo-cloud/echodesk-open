"""The module's own work items (`OrphanTask`): opened by the workflow (the three-month suspension decision, a
reassessment when the mother remarried), the wellbeing form (an area scored 1), a "my support was cut" complaint and a
second person record with the child's ID number (`duplicates.py`). A child never lands in the general task module.

Urgent kinds tell the responsible worker and the decide holders at once (`orphans.task_opened`); every open task
reminds on its due day (`orphans.task_due`). Texts carry the file number only.
"""

from datetime import date

from django.db import transaction
from django.utils import timezone

from . import choices as c
from .models import OrphanTask

URGENT_KINDS = frozenset({c.TaskKind.URGENT_WELLBEING, c.TaskKind.COMPLAINT_REVIEW})


def open_task(
    orphan,
    kind: str,
    *,
    source: str = "",
    due_on: date | None = None,
    assigned_to=None,
    note: str = "",
    user=None,
    decision=None,
    wellbeing=None,
    feedback=None,
) -> OrphanTask:
    """Open a task (inside the caller's transaction). The same open task of the same origin is not opened twice; a
    complaint's review is opened once per file, whatever became of it since (a closed review stays closed)."""
    existing = OrphanTask.objects.filter(orphan=orphan, kind=kind, status=c.TaskStatus.OPEN)
    if feedback is not None:
        existing = OrphanTask.objects.filter(orphan=orphan, kind=kind, feedback=feedback)
    elif decision is not None:
        existing = existing.filter(decision=decision)
    elif wellbeing is None:
        existing = existing.filter(source=source)
    else:
        existing = existing.none()
    found = existing.first()
    if found is not None:
        return found
    task = OrphanTask.objects.create(
        charity_id=orphan.charity_id,
        orphan=orphan,
        kind=kind,
        source=source[:24],
        due_on=due_on,
        assigned_to=assigned_to if assigned_to is not None else orphan.responsible_worker,
        note=note[:500],
        created_by=user,
        decision=decision,
        wellbeing=wellbeing,
        feedback=feedback,
    )
    if kind in URGENT_KINDS:
        task_id = task.pk

        def tell():
            from apps.autonotify.engine import fire

            found = OrphanTask.objects.filter(pk=task_id).first()
            if found is not None:
                fire("orphans.task_opened", found)

        # After commit: a rolled-back task tells nobody, and a signal (a complaint) never fires inside its sender.
        transaction.on_commit(tell)
    return task


def close_open(orphan, kind: str | None, *, user=None, note: str = "", status: str = c.TaskStatus.DONE) -> int:
    """Close every open task of this kind on the file (a reinstated or exited suspension, a new assessment); every
    open task of any kind for `kind=None` (the file closed)."""
    now = timezone.now()
    rows = OrphanTask.objects.filter(orphan=orphan, status=c.TaskStatus.OPEN)
    rows = list(rows if kind is None else rows.filter(kind=kind))
    for task in rows:
        task.status, task.closed_by, task.closed_at = status, user, now
        task.outcome_note = task.outcome_note or note[:1000]
        task.save(update_fields=["status", "closed_by", "closed_at", "outcome_note"])
    return len(rows)
