"""Visits, the wellbeing form, tasks, the needs plan and the supervision screen. Programme staff only
(`orphans.program`); writes need edit rights on the file.
"""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import DateField, Exists, Max, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce, Greatest, TruncDate
from django.utils import timezone

from apps.autonotify.times import zone_of
from apps.orphans import choices as c
from apps.orphans import classify, visits
from apps.orphans.codes import settings_for
from apps.orphans.models import (
    OrphanAccessLog,
    OrphanChange,
    OrphanDecision,
    OrphanFile,
    OrphanGoal,
    OrphanTask,
    OrphanVisit,
)
from apps.orphans.people import active_members
from apps.rbac.services import RBACService

from .access import OrphanAccess
from .common import charity_today, domain, file_qs, get_file, not_found
from .files import _log_access

LIST_MAX = 200
CLOSED = (c.ProgramStatus.EXITED, c.ProgramStatus.NOT_ELIGIBLE)
OPEN_GOALS = (c.GoalStatus.PLANNED, c.GoalStatus.IN_PROGRESS)
GOAL_REVIEW_MONTHS = 3
SUSPENSION_WARNING_DAYS = 14
DOCUMENT_WARNING_DAYS = 30
# A file counts as "without a recent update" this long after its visit interval ran out.
STALE_GRACE_DAYS = 30


def _person(user) -> dict | None:
    return {"id": user.id, "name": user.full_name} if user is not None else None


# ── visits ──


def _log_health_read(charity, access: OrphanAccess, orphan, shown: bool, detail: str) -> None:
    """Health values shown to an `orphans.health` holder leave a row in the access log (as the health record)."""
    if shown and access.sees_health:
        _log_access(charity, access, orphan, OrphanAccessLog.Action.HEALTH, detail)


def visit_out(visit: OrphanVisit, access: OrphanAccess) -> dict:
    """The visit's health status only for `orphans.health` holders (null for everyone else)."""
    return {
        "id": visit.id,
        "orphan_id": visit.orphan_id,
        "kind": visit.kind,
        "outcome": visit.outcome,
        "not_possible_reason": visit.not_possible_reason,
        "visit_date": visit.visit_date,
        "visited_by": _person(visit.visited_by),
        "child_seen": visit.child_seen,
        "same_address": visit.same_address,
        "same_caregiver": visit.same_caregiver,
        "school_attendance": visit.school_attendance,
        "health_status": visit.health_status if access.sees_health else None,
        "support_received": visit.support_received,
        "new_needs": visit.new_needs,
        "note": visit.note,
        "latitude": visit.latitude,
        "longitude": visit.longitude,
        "gps_accuracy": visit.gps_accuracy,
        "assessment_id": visit.assessment_id,
        "client_uuid": visit.client_uuid,
        "created_at": visit.created_at,
    }


def list_visits_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    rows = list(orphan.visits.select_related("visited_by"))
    _log_health_read(charity, access, orphan, any(v.health_status for v in rows), "visits")
    return [visit_out(v, access) for v in rows]


def record_visit_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> tuple[dict, bool]:
    """(visit, made now): the same `client_uuid` again answers the first record (200 instead of 201)."""
    access.require_full()
    with domain():
        visit, replayed = visits.record_visit(charity, orphan_id, user, access, data)
    found = OrphanVisit.objects.select_related("visited_by", "orphan").get(pk=visit.pk)
    _log_health_read(charity, access, found.orphan, bool(found.health_status), "visits")
    return visit_out(found, access), not replayed


# ── the wellbeing form ──


def _wellbeing_hidden(access: OrphanAccess) -> set[str]:
    """The protection score only for protection officers (a 1 there means a sealed draft exists for the household);
    the health and psychosocial scores only for `orphans.health` holders (health data, logged when shown)."""
    hidden = set() if access.has("protection") else {visits.PROTECTION_AREA}
    return hidden if access.sees_health else hidden | set(visits.HEALTH_AREAS)


def _shows_health(rows) -> bool:
    return any(getattr(row, area) is not None for row in rows for area in visits.HEALTH_AREAS)


def wellbeing_out(row, access: OrphanAccess) -> dict:
    """Areas the viewer may not read are null (`_wellbeing_hidden`) and left out of `urgent_areas`."""
    hidden = _wellbeing_hidden(access)
    return {
        "id": row.id,
        "orphan_id": row.orphan_id,
        "visit_id": row.visit_id,
        "assessed_on": row.assessed_on,
        **{area: None if area in hidden else getattr(row, area) for area in c.WELLBEING_AREAS},
        "urgent_areas": visits.urgent_areas(
            row, protection=visits.PROTECTION_AREA not in hidden, health=access.sees_health
        ),
        "note": row.note,
        "recorded_by": _person(row.recorded_by),
        "client_uuid": row.client_uuid,
        "created_at": row.created_at,
    }


def list_wellbeing_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    rows = list(orphan.wellbeing.select_related("recorded_by"))
    _log_health_read(charity, access, orphan, _shows_health(rows), "wellbeing")
    return [wellbeing_out(row, access) for row in rows]


def record_wellbeing_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> tuple[dict, bool]:
    access.require_full()
    with domain():
        row, replayed = visits.record_wellbeing(charity, orphan_id, user, access, data)
    from apps.orphans.models import OrphanWellbeing

    row = OrphanWellbeing.objects.select_related("recorded_by", "orphan").get(pk=row.pk)
    _log_health_read(charity, access, row.orphan, _shows_health([row]), "wellbeing")
    return wellbeing_out(row, access), not replayed


# ── tasks ──


def task_out(task: OrphanTask, today: date) -> dict:
    return {
        "id": task.id,
        "orphan_id": task.orphan_id,
        "file_number": task.orphan.file_number,
        "kind": task.kind,
        "source": task.source,
        "note": task.note,
        "due_on": task.due_on,
        "overdue": bool(task.status == c.TaskStatus.OPEN and task.due_on and task.due_on < today),
        "assigned_to": _person(task.assigned_to),
        "status": task.status,
        "outcome_note": task.outcome_note,
        "decision_id": task.decision_id,
        "wellbeing_id": task.wellbeing_id,
        "feedback_id": task.feedback_id,
        "created_at": task.created_at,
        "closed_by": _person(task.closed_by),
        "closed_at": task.closed_at,
    }


def _tasks(charity):
    return OrphanTask.objects.filter(charity=charity).select_related("orphan", "assigned_to", "closed_by")


def list_tasks_sync(charity, access: OrphanAccess, filters: dict) -> list[dict]:
    access.require_full()
    today = charity_today(charity)
    rows = _tasks(charity)
    if filters.get("status"):
        rows = rows.filter(status=filters["status"])
    if filters.get("kind"):
        rows = rows.filter(kind=filters["kind"])
    if filters.get("mine"):
        rows = rows.filter(assigned_to_id=access.user_id)
    return [task_out(task, today) for task in rows[:LIST_MAX]]


def file_tasks_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    today = charity_today(charity)
    return [task_out(task, today) for task in _tasks(charity).filter(orphan=orphan)]


def close_task_sync(charity, user, access: OrphanAccess, orphan_id, task_id, data: dict) -> dict:
    access.require_full()
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        if not (access.may_edit(orphan) or access.has("decide")):
            _refuse("error.orphans.edit_forbidden", 403)
        task = OrphanTask.objects.select_for_update().filter(orphan=orphan, pk=task_id).first()
        if task is None:
            raise not_found("task")
        if task.status != c.TaskStatus.OPEN:
            _refuse("error.orphans.task_closed", 409)
        if task.kind == c.TaskKind.SUSPENSION_DECISION:
            # Closed by the reinstate or exit decision only.
            _refuse("error.orphans.task_closes_by_decision", 409)
        note = (data.get("note") or "").strip()
        if len(note) < 3:
            _refuse("error.orphans.note_required")
        task.status, task.outcome_note = data["status"], note[:1000]
        task.closed_by, task.closed_at = user, timezone.now()
        task.save(update_fields=["status", "outcome_note", "closed_by", "closed_at"])
        OrphanChange.objects.create(
            orphan=orphan, action="task", fields=[{"field": f"task.{task.kind}", "after": task.status}], changed_by=user
        )
    return task_out(_tasks(charity).get(pk=task.pk), charity_today(charity))


def _refuse(code: str, status: int = 400):
    from fastapi import HTTPException

    raise HTTPException(status_code=status, detail=code)


# ── the needs plan ──


def goal_out(goal: OrphanGoal) -> dict:
    return {
        "id": goal.id,
        "household_id": goal.household_id,
        "orphan_id": goal.orphan_id,
        "file_number": goal.orphan.file_number if goal.orphan_id else None,
        "area": goal.area,
        "goal": goal.goal,
        "responsible": _person(goal.responsible),
        "due_on": goal.due_on,
        "status": goal.status,
        "referral_note": goal.referral_note,
        "outcome": goal.outcome,
        "next_review_on": goal.next_review_on,
        "last_reviewed_on": goal.last_reviewed_on,
        "created_at": goal.created_at,
        "updated_at": goal.updated_at,
    }


def _goals(charity):
    return OrphanGoal.objects.filter(charity=charity).select_related("orphan", "responsible")


def file_goals_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    """The household's plan: its own goals and this child's (another child's goals stay on that child's file)."""
    access.require_full()
    orphan = get_file(charity, orphan_id)
    rows = _goals(charity).filter(household_id=orphan.household_id).filter(Q(orphan__isnull=True) | Q(orphan=orphan))
    return [goal_out(goal) for goal in rows]


def goals_due_sync(charity, access: OrphanAccess) -> list[dict]:
    access.require_full()
    today = charity_today(charity)
    rows = _goals(charity).filter(status__in=OPEN_GOALS, next_review_on__lte=today + timedelta(days=7))
    rows = rows.exclude(orphan__status__in=CLOSED)
    return [goal_out(goal) for goal in rows.order_by("next_review_on")[:LIST_MAX]]


def _check_responsible(charity, user_id) -> None:
    """A goal's responsible gets its review reminders (file number, household code): active members of the organization
    who hold `orphans.program` only."""
    if user_id is None:
        return
    membership = active_members(charity).filter(user_id=user_id).first()
    if membership is None or "orphans.program" not in RBACService.get_user_permissions(membership.user, charity):
        _refuse("error.orphans.worker_not_member")


GOAL_FIELDS = ("area", "goal", "due_on", "status", "referral_note", "outcome", "next_review_on")
GOAL_DATES = ("due_on", "next_review_on")
# Never cleared: null leaves them as they are.
GOAL_REQUIRED = ("area", "goal", "status")


def _goal_values(data: dict) -> dict:
    """The sent goal fields, texts trimmed; a cleared text is "", a cleared date None, a null area, goal or status
    leaves it unchanged."""
    out = {}
    for name in GOAL_FIELDS:
        if name not in data:
            continue
        value = data[name]
        if value is None and name in GOAL_REQUIRED:
            continue
        if isinstance(value, str):
            value = value.strip()
        elif value is None and name not in GOAL_DATES:
            value = ""
        out[name] = value
    return out


def create_goal_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    access.require_full()
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        _check_responsible(charity, data.get("responsible_id"))
        today = charity_today(charity)
        values = _goal_values(data)
        values["next_review_on"] = values.get("next_review_on") or classify.add_months(today, GOAL_REVIEW_MONTHS)
        if not values.get("goal") or not values.get("area"):
            _refuse("error.orphans.goal_required")
        goal = OrphanGoal.objects.create(
            charity=charity,
            household_id=orphan.household_id,
            orphan=orphan if data.get("for_child", True) else None,
            responsible_id=data.get("responsible_id") or user.id,
            created_by=user,
            **values,
        )
        OrphanChange.objects.create(
            orphan=orphan, action="goal", fields=[{"field": f"goal.{goal.area}", "after": goal.status}], changed_by=user
        )
    return goal_out(_goals(charity).get(pk=goal.pk))


def update_goal_sync(charity, user, access: OrphanAccess, orphan_id, goal_id, data: dict) -> dict:
    access.require_full()
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        goal = (
            OrphanGoal.objects.select_for_update()
            .filter(charity=charity, household_id=orphan.household_id, pk=goal_id)
            .filter(Q(orphan__isnull=True) | Q(orphan=orphan))
            .first()
        )
        if goal is None:
            raise not_found("goal")
        if "responsible_id" in data:
            _check_responsible(charity, data["responsible_id"])
            goal.responsible_id = data["responsible_id"]
        before = goal.status
        values = _goal_values(data)
        if any(values.get(name) == "" for name in GOAL_REQUIRED):
            # A goal never loses its text, area or status (`null` leaves them as they are).
            _refuse("error.orphans.goal_required")
        for name, value in values.items():
            setattr(goal, name, value)
        if data.get("reviewed"):
            today = charity_today(charity)
            goal.last_reviewed_on = today
            if "next_review_on" not in data:
                goal.next_review_on = classify.add_months(today, GOAL_REVIEW_MONTHS)
        goal.save()
        if goal.status != before:
            OrphanChange.objects.create(
                orphan=orphan,
                action="goal",
                fields=[{"field": f"goal.{goal.area}", "before": before, "after": goal.status}],
                changed_by=user,
            )
    return goal_out(_goals(charity).get(pk=goal.pk))


# ── supervision ──


def _file_row(orphan: OrphanFile, **extra) -> dict:
    return {
        "orphan_id": orphan.id,
        "file_number": orphan.file_number,
        "full_name": orphan.child.full_name,
        "status": orphan.status,
        "responsible_worker": _person(orphan.responsible_worker),
        **extra,
    }


def supervision_sync(charity, access: OrphanAccess, *, mine: bool = False) -> dict:
    """The supervisor's screen: visits due and overdue, files without a recent update, candidates without an intake
    visit, decisions waiting, suspensions near their three months, open and overdue tasks, documents expiring,
    needs-plan reviews, households due for reassessment. Closed files never appear. Lists are capped (`LIST_MAX`);
    `counts` are whole."""
    access.require_full()
    today = charity_today(charity)
    settings = settings_for(charity)
    files = file_qs(charity).exclude(status__in=CLOSED)
    if mine:
        files = files.filter(responsible_worker_id=access.user_id)
    soon = today + timedelta(days=14)
    due = files.filter(next_visit_date__gte=today, next_visit_date__lte=soon).order_by("next_visit_date")
    overdue = files.filter(next_visit_date__lt=today).order_by("next_visit_date")
    # A done intake visit since the file last became a candidate (a re-admitted file needs a new one). The day is an
    # annotation of the outer query: an expression over `OuterRef`s inside the subquery cannot resolve its type.
    intake_since = OrphanVisit.objects.filter(
        orphan=OuterRef("pk"),
        kind=c.VisitKind.INTAKE,
        outcome=c.VisitOutcome.DONE,
        visit_date__gte=OuterRef("candidate_since"),
    )
    zone = zone_of(charity)
    intake_missing = (
        files.filter(status=c.ProgramStatus.CANDIDATE)
        .annotate(candidate_since=TruncDate(Coalesce("status_changed_at", "created_at"), tzinfo=zone))
        .exclude(Exists(intake_since))
    )
    stale = _stale_files(files, settings, today, zone)
    decisions = OrphanDecision.objects.filter(charity=charity, outcome=c.DecisionOutcome.PENDING).select_related(
        "orphan"
    )
    if mine:
        decisions = decisions.filter(orphan__responsible_worker_id=access.user_id)
    tasks = (
        OrphanTask.objects.filter(charity=charity, status=c.TaskStatus.OPEN)
        .exclude(orphan__status__in=CLOSED)
        .select_related("orphan", "assigned_to", "closed_by")
    )
    if mine:
        tasks = tasks.filter(Q(assigned_to_id=access.user_id) | Q(orphan__responsible_worker_id=access.user_id))
    suspensions = tasks.filter(
        kind=c.TaskKind.SUSPENSION_DECISION, due_on__lte=today + timedelta(SUSPENSION_WARNING_DAYS)
    )
    from apps.orphans.models import OrphanDocument

    documents = (
        OrphanDocument.objects.filter(
            orphan__in=files, present=True, valid_until__lte=today + timedelta(days=DOCUMENT_WARNING_DAYS)
        )
        .select_related("orphan__child", "orphan__responsible_worker")
        .order_by("valid_until")
    )
    goals = OrphanGoal.objects.filter(charity=charity, status__in=OPEN_GOALS, next_review_on__lte=today).exclude(
        orphan__status__in=CLOSED
    )
    if mine:
        goals = goals.filter(responsible_id=access.user_id)
    reassessment = _reassessment_due(files, settings, today)
    return {
        "today": today,
        "counts": {
            "visits_due": due.count(),
            "visits_overdue": overdue.count(),
            "stale_files": stale.count(),
            "intake_visit_missing": intake_missing.count(),
            "decisions_waiting": decisions.count(),
            "suspensions_near_deadline": suspensions.count(),
            "tasks_open": tasks.count(),
            "tasks_overdue": tasks.filter(due_on__lt=today).count(),
            "documents_expiring": documents.count(),
            "goals_review_due": goals.count(),
            "reassessment_due": len(reassessment),
        },
        "visits_due": [_file_row(o, next_visit_date=o.next_visit_date) for o in due[:LIST_MAX]],
        "visits_overdue": [_file_row(o, next_visit_date=o.next_visit_date) for o in overdue[:LIST_MAX]],
        "stale_files": [_file_row(o, last_update=o.last_update) for o in stale[:LIST_MAX]],
        "intake_visit_missing": [_file_row(o) for o in intake_missing[:LIST_MAX]],
        "decisions_waiting": [
            {
                "decision_id": d.id,
                "orphan_id": d.orphan_id,
                "file_number": d.orphan.file_number,
                "kind": d.kind,
                "prepared_at": d.prepared_at,
                "days_waiting": (today - d.prepared_at.date()).days,
            }
            for d in decisions.order_by("prepared_at")[:LIST_MAX]
        ],
        "suspensions_near_deadline": [task_out(t, today) for t in suspensions.order_by("due_on")[:LIST_MAX]],
        "tasks": [task_out(t, today) for t in tasks.order_by("due_on")[:LIST_MAX]],
        "documents_expiring": [
            _file_row(d.orphan, doc_type=d.doc_type, valid_until=d.valid_until, expired=d.valid_until < today)
            for d in documents[:LIST_MAX]
        ],
        "goals_review_due": [
            goal_out(g) for g in goals.select_related("orphan", "responsible").order_by("next_review_on")[:LIST_MAX]
        ],
        "reassessment_due": reassessment[:LIST_MAX],
    }


def _stale_files(files, settings, today: date, zone):
    """Open files with no done intake or presence visit within the visit interval plus `STALE_GRACE_DAYS` — counted,
    before their first visit, from the intake date or the day the file was made here, whichever is later (a
    legacy file imported today is not stale today). They surface even when `next_visit_date` was moved or never set.
    Oldest first, `last_update` annotated."""
    latest_visit = (
        OrphanVisit.objects.filter(orphan=OuterRef("pk"), kind__in=visits.MOVES_NEXT_VISIT, outcome=c.VisitOutcome.DONE)
        .order_by("-visit_date")
        .values("visit_date")[:1]
    )
    cutoff = classify.add_months(today, -settings.visit_interval_months) - timedelta(days=STALE_GRACE_DAYS)
    arrived = TruncDate("created_at", tzinfo=zone)  # the organization's day the file was made
    return (
        files.annotate(
            last_update=Coalesce(
                Subquery(latest_visit),
                # Both arguments are non-null: SQLite's MAX() would answer NULL for a NULL one.
                Greatest(Coalesce("intake_date", arrived), arrived),
                output_field=DateField(),
            )
        )
        .filter(last_update__lt=cutoff)
        .order_by("last_update", "file_number")
    )


def _reassessment_due(files, settings, today: date) -> list[dict]:
    """Active files whose household's latest assessment is older than the interval (or missing)."""
    from apps.assessments.models import HouseholdAssessment

    active = list(files.filter(status=c.ProgramStatus.ACTIVE))
    households = {orphan.household_id for orphan in active}
    latest = dict(
        HouseholdAssessment.objects.filter(household_id__in=households)
        .values("household_id")
        .annotate(last=Max("visit_date"))
        .values_list("household_id", "last")
    )
    return [
        _file_row(orphan, last_assessment=latest.get(orphan.household_id))
        for orphan in active
        if visits.reassessment_due(orphan, settings, today, latest.get(orphan.household_id))
    ]


def visit_plan_sync(charity, access: OrphanAccess, start: date, end: date, *, mine: bool = False) -> list[dict]:
    """Files whose next visit falls in [start, end] (at most 92 days), by date: the field team's route list."""
    access.require_full()
    if end < start or (end - start).days > 92:
        _refuse("error.orphans.invalid_dates")
    rows = file_qs(charity).exclude(status__in=CLOSED).filter(next_visit_date__range=(start, end))
    if mine:
        rows = rows.filter(responsible_worker_id=access.user_id)
    return [
        _file_row(
            o,
            next_visit_date=o.next_visit_date,
            household_code=o.household.code,
            city=o.household.city,
        )
        for o in rows.order_by("next_visit_date", "file_number")[:LIST_MAX]
    ]
