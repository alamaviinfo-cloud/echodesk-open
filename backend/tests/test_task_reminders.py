"""`notify_due_tasks`: one bell per person, task and due state, however often the command runs."""

import io
from datetime import datetime, timedelta, timezone

import pytest
from django.core.management import call_command

from apps.tasks.models import Notification, Task
from apps.tasks.reminders import send_due_reminders
from apps.tenants.models import Membership
from tests.people import member_with
from tests.task_helpers import new_board, new_task

pytestmark = pytest.mark.django_db

NOON = datetime(2026, 10, 21, 12, tzinfo=timezone.utc)
TODAY = NOON.date()


@pytest.fixture
def person(charity, make_user):
    return member_with(charity, make_user, "person@example.org", "tasks.view")


def states(user) -> list[tuple[str, str]]:
    rows = Notification.objects.filter(recipient=user, type="task_due")
    return sorted((row.payload["title"], row.payload["state"]) for row in rows)


def test_each_due_state_rings_once_and_a_new_date_starts_over(charity, person):
    task = new_task(new_board(charity), "Rent", to=[person], due_date=TODAY + timedelta(days=2))
    for day, sent in ((0, 1), (0, 0), (1, 0), (2, 1), (3, 1), (4, 0)):
        assert send_due_reminders(NOON + timedelta(days=day)) == sent, day
    assert states(person) == [("Rent", "due_soon"), ("Rent", "due_today"), ("Rent", "overdue")]
    Task.objects.filter(pk=task.pk).update(due_date=TODAY + timedelta(days=6))
    assert send_due_reminders(NOON + timedelta(days=4)) == 1


def test_only_open_recent_work_of_active_people_and_organizations_rings(charity, other_charity, person, make_user):
    board, archived = new_board(charity), new_board(charity, "Old")
    archived.is_archived = True
    archived.save()
    gone = member_with(charity, make_user, "gone@example.org", "tasks.view")
    Membership.objects.filter(user=gone).update(status=Membership.Status.SUSPENDED)
    other = member_with(other_charity, make_user, "other@example.org", "tasks.view")
    other_charity.is_active = False
    other_charity.save(update_fields=["is_active"])

    new_task(board, "Rings", to=[person, gone], due_date=TODAY)
    new_task(board, "Done", to=[person], due_date=TODAY, is_completed=True)
    new_task(board, "Forgotten long ago", to=[person], due_date=TODAY - timedelta(days=8))
    new_task(board, "Far away", to=[person], due_date=TODAY + timedelta(days=3))
    new_task(board, "Undated", to=[person])
    new_task(archived, "On an archived board", to=[person], due_date=TODAY)
    new_task(new_board(other_charity), "In a blocked organization", to=[other], due_date=TODAY)
    assert send_due_reminders(NOON) == 1
    assert states(person) == [("Rings", "due_today")] and not states(gone) and not states(other)


def test_the_day_is_the_organizations_own(charity, person):
    charity.timezone = "Europe/Istanbul"
    charity.save(update_fields=["timezone"])
    new_task(new_board(charity), "Rent", to=[person], due_date=TODAY + timedelta(days=1))
    # 22:30 UTC is already the next day in Istanbul.
    send_due_reminders(NOON.replace(hour=22, minute=30))
    assert states(person) == [("Rent", "due_today")]


def test_the_command_says_how_many_it_sent(charity, person):
    from django.utils import timezone as django_timezone

    new_task(new_board(charity), to=[person], due_date=django_timezone.localdate())
    out = io.StringIO()
    call_command("notify_due_tasks", stdout=out)
    assert "1" in out.getvalue() and Notification.objects.filter(type="task_due").count() == 1
