"""Due-date reminders: the bell tells each member assignee when their task's due state changes.

A task passes through up to three states: due soon (two days ahead), due today, overdue. Each assignee gets one
notification per state. What was sent is known by (recipient, task, due date, state), so running the job again repeats
nothing and moving the due date starts the sequence over.

Only tasks at most `OVERDUE_MAX_DAYS` late ring: the first run over old data must not send a burst for tasks forgotten
months ago.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.tenants.models import Charity, Membership

from .models import Notification, TaskAssignment

DUE_SOON_DAYS = 2
OVERDUE_MAX_DAYS = 7


def due_state(due: date, today: date) -> str | None:
    if due < today:
        return "overdue"
    if due == today:
        return "due_today"
    return "due_soon" if due <= today + timedelta(days=DUE_SOON_DAYS) else None


def pending(charity: Charity, today: date) -> list[Notification]:
    """The reminders not sent yet (unsaved)."""
    assignments = TaskAssignment.objects.filter(
        membership__status=Membership.Status.ACTIVE,
        task__charity=charity,
        task__is_completed=False,
        task__board__is_archived=False,
        task__due_date__gte=today - timedelta(days=OVERDUE_MAX_DAYS),
        task__due_date__lte=today + timedelta(days=DUE_SOON_DAYS),
    ).select_related("task", "membership")
    sent = set(
        Notification.objects.filter(
            charity=charity, type=Notification.Type.TASK_DUE, task__in=[a.task_id for a in assignments]
        ).values_list("recipient_id", "task_id", "payload__due_date", "payload__state")
    )
    rows = []
    for assignment in assignments:
        task, user_id = assignment.task, assignment.membership.user_id
        state, due = due_state(task.due_date, today), task.due_date.isoformat()
        if (user_id, task.id, due, state) in sent:
            continue
        rows.append(
            Notification(
                charity=charity,
                recipient_id=user_id,
                type=Notification.Type.TASK_DUE,
                task=task,
                payload={
                    "title": task.title,
                    "state": state,
                    "due_date": due,
                    "days": abs((today - task.due_date).days),
                },
            )
        )
    return rows


def send_due_reminders(now: datetime | None = None) -> int:
    """Every active organization, each on its own calendar day. Returns how many reminders were sent."""
    now = now or timezone.now()
    count = 0
    for charity in Charity.objects.filter(is_active=True):
        today = now.astimezone(ZoneInfo(charity.timezone or "UTC")).date()
        count += len(Notification.objects.bulk_create(pending(charity, today)))
    return count
