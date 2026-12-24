"""The data behind the orphan module's automatic notifications (`apps/orphans/autonotify.py`).

Texts carry the file number and a date only: never a name, an address, a class or a reason. Protection
notices carry nothing at all ("a new item in the protection track"). Recipients are staff only (`user:<id>`).
"""

import uuid
from datetime import date, time, timedelta

from apps.autonotify import staff, times

from . import choices as c
from .people import holders_of

MORNING = time(9, 0)
CLOSED = (c.ProgramStatus.EXITED, c.ProgramStatus.NOT_ELIGIBLE)
DONE_GOALS = (c.GoalStatus.ACHIEVED, c.GoalStatus.NOT_ACHIEVED, c.GoalStatus.CANCELLED)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _uuids(ids) -> list:
    out = []
    for raw in ids:
        try:
            out.append(uuid.UUID(str(raw)))
        except TypeError, ValueError:
            continue
    return out


def format_day(day: date | None, locale: str) -> str:
    if day is None:
        return ""
    if locale not in ("tr", "ar"):
        return f"{day.day} {MONTHS[day.month - 1]} {day.year}"
    if locale == "ar":
        return f"{day.day:02d}/{day.month:02d}/{day.year}"
    return f"{day.day:02d}.{day.month:02d}.{day.year}"


def _morning(charity, day: date | None):
    return times.at_local(charity, day, MORNING) if day else None


def _window(charity, start, end) -> tuple[date, date]:
    return times.local(charity, start).date() - timedelta(days=1), times.local(charity, end).date() + timedelta(days=1)


# ── people ──


def _deciders(charity, *, exclude=None) -> list:
    team = _programme(charity)
    return [user for user in holders_of(charity, "orphans.decide") if user.pk in team and user.pk != exclude]


def _programme(charity) -> set:
    return {user.pk for user in holders_of(charity, "orphans.program")}


def _on_programme(charity, user):
    """The person a file, task or goal names, while they still hold `orphans.program`: a notice names the child's
    file number."""
    return user if user is not None and user.pk in _programme(charity) else None


def _with(users) -> list:
    seen, out = set(), []
    for user in users:
        if user is not None and user.pk not in seen and user.is_active:
            seen.add(user.pk)
            out.append(staff.recipient(user))
    return out


def _worker_of(orphan) -> list:
    """The responsible worker; the decide holders when the file has none (a reminder never goes nowhere)."""
    worker = _on_programme(orphan.charity, orphan.responsible_worker)
    return _with([worker]) or _with(_deciders(orphan.charity))


def file_worker(orphan) -> list:
    return _worker_of(orphan)


def file_team(orphan) -> list:
    return _with([_on_programme(orphan.charity, orphan.responsible_worker), *_deciders(orphan.charity)])


def document_worker(document) -> list:
    return _worker_of(document.orphan)


def document_team(document) -> list:
    """The responsible worker and the decide holders (the supervisor): an expiring document is both their work."""
    return file_team(document.orphan)


def decision_deciders(decision) -> list:
    """Everyone who may decide it: holders of `orphans.decide` except the person who prepared it (four eyes)."""
    return _with(_deciders(decision.orphan.charity, exclude=decision.prepared_by_id))


def task_assignee(task) -> list:
    charity = task.orphan.charity
    return _with([_on_programme(charity, task.assigned_to)]) or _with(_deciders(charity))


def task_team(task) -> list:
    charity = task.orphan.charity
    return _with([_on_programme(charity, task.assigned_to), *_deciders(charity)])


def goal_responsible(goal) -> list:
    return _with([_on_programme(goal.charity, goal.responsible)]) or _with(_deciders(goal.charity))


def protection_officers(concern) -> list:
    return _with(holders_of(concern.charity, "orphans.protection"))


def names(charity, refs) -> dict:
    return staff.names(charity, refs)


# ── loading (charity-scoped) ──


def load_files(charity, ids) -> dict:
    from .models import OrphanFile

    rows = OrphanFile.objects.filter(charity=charity, id__in=_uuids(ids)).select_related(
        "charity", "responsible_worker"
    )
    return {str(row.pk): row for row in rows}


def load_documents(charity, ids) -> dict:
    from .models import OrphanDocument

    rows = OrphanDocument.objects.filter(orphan__charity=charity, id__in=_uuids(ids)).select_related(
        "orphan__charity", "orphan__responsible_worker"
    )
    return {str(row.pk): row for row in rows}


def load_decisions(charity, ids) -> dict:
    from .models import OrphanDecision

    rows = OrphanDecision.objects.filter(charity=charity, id__in=_uuids(ids)).select_related("orphan__charity")
    return {str(row.pk): row for row in rows}


def load_tasks(charity, ids) -> dict:
    from .models import OrphanTask

    rows = OrphanTask.objects.filter(charity=charity, id__in=_uuids(ids)).select_related(
        "orphan__charity", "assigned_to"
    )
    return {str(row.pk): row for row in rows}


def load_goals(charity, ids) -> dict:
    from .models import OrphanGoal

    rows = OrphanGoal.objects.filter(charity=charity, id__in=_uuids(ids)).select_related(
        "charity", "orphan", "household", "responsible"
    )
    return {str(row.pk): row for row in rows}


def load_concerns(charity, ids) -> dict:
    from .models import ProtectionConcern

    rows = ProtectionConcern.objects.filter(charity=charity, id__in=_uuids(ids)).select_related("charity")
    return {str(row.pk): row for row in rows}


# ── anchors ──


def next_visit_at(orphan):
    if orphan.status in CLOSED:
        return None
    return _morning(orphan.charity, orphan.next_visit_date)


def document_expires_at(document):
    if not document.present or document.orphan.status in CLOSED:
        return None
    return _morning(document.orphan.charity, document.valid_until)


def decision_prepared_at(decision):
    return decision.prepared_at if decision.outcome == c.DecisionOutcome.PENDING else None


def task_due_at(task):
    if task.status != c.TaskStatus.OPEN or task.orphan.status in CLOSED:
        return None
    return _morning(task.orphan.charity, task.due_on)


def suspension_due_at(task):
    if task.kind != c.TaskKind.SUSPENSION_DECISION:
        return None
    return task_due_at(task)


def goal_review_at(goal):
    if goal.status in DONE_GOALS or (goal.orphan_id and goal.orphan.status in CLOSED):
        return None
    return _morning(goal.charity, goal.next_review_on)


def concern_follow_up_at(concern):
    if concern.status not in (c.ConcernStatus.DRAFT, c.ConcernStatus.OPEN):
        return None
    return _morning(concern.charity, concern.next_follow_up_on)


# ── candidates (offset rules) ──


def file_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import OrphanFile

    first, last = _window(charity, start, end)
    return list(
        OrphanFile.objects.filter(charity=charity, next_visit_date__range=(first, last))
        .exclude(status__in=CLOSED)
        .select_related("charity", "responsible_worker")
    )


def document_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import OrphanDocument

    first, last = _window(charity, start, end)
    return list(
        OrphanDocument.objects.filter(orphan__charity=charity, present=True, valid_until__range=(first, last))
        .exclude(orphan__status__in=CLOSED)
        .select_related("orphan__charity", "orphan__responsible_worker")
    )


def decision_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import OrphanDecision

    return list(
        OrphanDecision.objects.filter(
            charity=charity, outcome=c.DecisionOutcome.PENDING, prepared_at__range=(start, end)
        ).select_related("orphan__charity")
    )


def task_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import OrphanTask

    first, last = _window(charity, start, end)
    rows = OrphanTask.objects.filter(charity=charity, status=c.TaskStatus.OPEN, due_on__range=(first, last)).exclude(
        orphan__status__in=CLOSED
    )
    if anchor_key == "suspension_due":
        rows = rows.filter(kind=c.TaskKind.SUSPENSION_DECISION)
    return list(rows.select_related("orphan__charity", "assigned_to"))


def goal_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import OrphanGoal

    first, last = _window(charity, start, end)
    return list(
        OrphanGoal.objects.filter(charity=charity, next_review_on__range=(first, last))
        .exclude(status__in=DONE_GOALS)
        .exclude(orphan__status__in=CLOSED)
        .select_related("charity", "orphan", "household", "responsible")
    )


def concern_candidates(charity, anchor_key: str, start, end) -> list:
    from .models import ProtectionConcern

    first, last = _window(charity, start, end)
    return list(
        ProtectionConcern.objects.filter(
            charity=charity,
            status__in=(c.ConcernStatus.DRAFT, c.ConcernStatus.OPEN),
            next_follow_up_on__range=(first, last),
        ).select_related("charity")
    )


# ── values (file number and a date, nothing else) ──


def file_values(orphan, locale: str) -> dict:
    return {"file": orphan.file_number, "date": format_day(orphan.next_visit_date, locale)}


def document_values(document, locale: str) -> dict:
    return {"file": document.orphan.file_number, "date": format_day(document.valid_until, locale)}


def decision_values(decision, locale: str) -> dict:
    return {"file": decision.orphan.file_number, "date": format_day(decision.prepared_at.date(), locale)}


def task_values(task, locale: str) -> dict:
    return {"file": task.orphan.file_number, "date": format_day(task.due_on, locale)}


def goal_values(goal, locale: str) -> dict:
    number = goal.orphan.file_number if goal.orphan_id else goal.household.code
    return {"file": number, "date": format_day(goal.next_review_on, locale)}


def concern_values(concern, locale: str) -> dict:
    return {}


# ── send-log labels (programme staff only; never for protection) ──


def file_labels(charity, ids) -> dict:
    from .models import OrphanFile

    return {
        str(pk): number
        for pk, number in OrphanFile.objects.filter(charity=charity, id__in=_uuids(ids)).values_list(
            "id", "file_number"
        )
    }


def document_labels(charity, ids) -> dict:
    from .models import OrphanDocument

    return {
        str(pk): number
        for pk, number in OrphanDocument.objects.filter(orphan__charity=charity, id__in=_uuids(ids)).values_list(
            "id", "orphan__file_number"
        )
    }


def decision_labels(charity, ids) -> dict:
    from .models import OrphanDecision

    return {
        str(pk): number
        for pk, number in OrphanDecision.objects.filter(charity=charity, id__in=_uuids(ids)).values_list(
            "id", "orphan__file_number"
        )
    }


def task_labels(charity, ids) -> dict:
    from .models import OrphanTask

    return {
        str(pk): number
        for pk, number in OrphanTask.objects.filter(charity=charity, id__in=_uuids(ids)).values_list(
            "id", "orphan__file_number"
        )
    }


def goal_labels(charity, ids) -> dict:
    from .models import OrphanGoal

    return {
        str(goal.pk): goal.orphan.file_number if goal.orphan_id else goal.household.code
        for goal in OrphanGoal.objects.filter(charity=charity, id__in=_uuids(ids)).select_related("orphan", "household")
    }
