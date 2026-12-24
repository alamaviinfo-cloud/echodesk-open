"""One person's notification choices and the daily digest: counts only, and only of what they may still see."""

from datetime import timedelta

import pytest
import time_machine
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.notifications import digest
from apps.notifications.groups import GROUP_OF, GROUPS
from apps.notifications.models import NotificationPreference
from apps.tasks.models import Notification, Task, TaskBoard, TaskSection
from apps.tenants.models import Charity, Membership
from tests.conftest import auth_headers
from tests.people import member_with, role_of

pytestmark = pytest.mark.django_db(transaction=True)


def test_every_bell_belongs_to_a_group():
    assert set(GROUP_OF) == set(Notification.Type.values)


async def test_everyone_sets_only_their_own_choices(client, charity, owner_user, member_user, member_membership):
    url = f"/api/v1/charities/{charity.id}/notification-preferences"
    mine = await client.get(url, headers=auth_headers(member_user))
    assert [(row["group"], row["email"]) for row in mine.json()] == [(group, False) for group in GROUPS]
    saved = await client.put(url, json=[{"group": "work", "email": True}], headers=auth_headers(member_user))
    assert {row["group"]: row["email"] for row in saved.json()}["work"] is True
    assert not any(row["email"] for row in (await client.get(url, headers=auth_headers(owner_user))).json())

    wrong = [{"group": "legal", "email": True}, {"group": "unknown", "email": True}]
    refused = await client.put(url, json=wrong, headers=auth_headers(member_user))
    assert (refused.status_code, refused.json()["detail"]) == (422, "error.notifications.unknown_group")
    assert await NotificationPreference.objects.acount() == 1


# ── The digest ───────────────────────────────────────────────────────────────


@pytest.fixture
def reader(charity, make_user):
    user = member_with(charity, make_user, "reader@example.org", "tasks.view")
    NotificationPreference.objects.create(charity=charity, user=user, group="work", email=True)
    return user


def _bell(charity, user, title="Call the school", **fields):
    board, _ = TaskBoard.objects.get_or_create(charity=charity, name="Board")
    section, _ = TaskSection.objects.get_or_create(board=board, name="To do")
    task = Task.objects.create(charity=charity, board=board, section=section, title=title)
    return Notification.objects.create(charity=charity, recipient=user, type="task_assigned", task=task, **fields)


def test_the_digest_counts_and_never_quotes(charity, reader, mailoutbox):
    for _ in range(2):
        _bell(charity, reader)
    _bell(charity, reader, read_at=timezone.now())
    later = timezone.now() + timedelta(seconds=1)
    assert digest.send_due(later) == 1
    (mail,) = mailoutbox
    assert mail.to == [reader.email]
    assert "2 unread in tasks" in mail.body
    assert "Call the school" not in f"{mail.body}{mail.alternatives[0][0]}"
    # Counted once: the next day has nothing new.
    assert digest.send_due(later + timedelta(days=1)) == 0


def test_no_choice_no_digest(charity, reader, mailoutbox):
    NotificationPreference.objects.update(email=False)
    _bell(charity, reader)
    assert digest.send_due(timezone.now() + timedelta(seconds=1)) == 0


@pytest.mark.parametrize("gone", ["suspended", "account closed", "organization blocked", "permission taken"])
def test_whoever_lost_access_gets_no_digest(charity, reader, mailoutbox, gone):
    _bell(charity, reader)
    if gone == "suspended":
        Membership.objects.filter(user=reader).update(status=Membership.Status.SUSPENDED)
    elif gone == "account closed":
        type(reader).objects.filter(pk=reader.pk).update(is_active=False)
    elif gone == "organization blocked":
        Charity.objects.filter(pk=charity.pk).update(is_active=False)
    else:
        role_of(reader, charity).permissions.clear()
    assert digest.send_due(timezone.now() + timedelta(seconds=1)) == 0
    assert mailoutbox == []


async def test_a_member_who_was_suspended_keeps_no_window_through_their_bells(client, charity, reader):
    """The bell list and marking it read need an active membership, like every route of an organization."""
    bell = await sync_to_async(_bell)(charity, reader)
    url = f"/api/v1/charities/{charity.id}/notifications"
    assert (await client.get(url, headers=auth_headers(reader))).status_code == 200
    await Membership.objects.filter(user=reader).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(url, headers=auth_headers(reader))).status_code == 403
    marked = await client.post(f"{url}/mark-read", json={"ids": [str(bell.pk)]}, headers=auth_headers(reader))
    assert marked.status_code == 403


def test_a_bell_older_than_a_week_is_not_counted(charity, reader):
    _bell(charity, reader)
    with time_machine.travel(timezone.now() + timedelta(days=8), tick=False):
        assert digest.send_due() == 0
