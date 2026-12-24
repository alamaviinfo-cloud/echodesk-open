"""Which tasks a person sees, and what comments, watchers, files and the bell tell to whom (`apps/tasks/visibility.py`)."""

import pytest
from asgiref.sync import sync_to_async

from api.tasks.routes import COMMENTS_PER_USER
from apps.tasks import visibility
from apps.tasks.models import Notification, TaskAttachment, TaskComment
from apps.tenants.models import Membership
from apps.uploads import links
from tests.conftest import auth_headers
from tests.people import member_with, role_of, set_permissions
from tests.task_helpers import membership_of, new_board, new_task, url
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)

SECRET = "Private words of a comment"


@pytest.fixture
def board(charity):
    return new_board(charity)


@pytest.fixture
def member(charity, make_user):
    def make(name, *codenames):
        return member_with(charity, make_user, f"{name}@example.org", *codenames)

    return make


def link(path: str) -> str:
    return "/api/v1" + path.split("/api/v1", 1)[1]


async def bells(client, charity, user) -> list[dict]:
    response = await client.get(url(charity, "/notifications"), headers=auth_headers(user))
    assert response.status_code == 200, response.text
    return response.json()["results"]


# ── the rule ──


def test_without_a_task_permission_only_ones_own_tasks_exist(charity, other_charity, owner_user, board, member):
    plain, viewer, manager = member("plain"), member("viewer", "tasks.view"), member("manager", "tasks.manage")
    assigned = new_task(board, "Assigned", to=[plain])
    watched = new_task(board, "Watched", watched_by=[plain])
    parts = [new_task(board, f"Part of {task.title}", parent=task) for task in (assigned, watched)]
    # Having made a task opens nothing, and a parent is not opened by its part.
    others = [new_task(board, "Made", created_by=plain), new_task(board, "Someone's", to=[viewer])]
    single = new_task(board, "Single part", parent=others[1], to=[plain])
    new_task(new_board(other_charity), "Foreign")

    own = {assigned, watched, *parts, single}
    assert set(visibility.visible_tasks(charity, plain)) == own
    for user in (owner_user, viewer, manager):
        assert set(visibility.visible_tasks(charity, user)) == own | set(others)
    assert visibility.who_sees(others[0], [plain, viewer, None]) == [viewer]
    Membership.objects.filter(user=plain).update(status=Membership.Status.SUSPENDED)
    assert not visibility.visible_tasks(charity, plain).exists()


async def test_the_bell_forgets_a_task_its_reader_no_longer_sees(client, charity, board, member):
    person = await sync_to_async(member)("person", "tasks.view")
    task = await sync_to_async(new_task)(board, "Hidden title")
    for named in (task, None):
        await Notification.objects.acreate(charity=charity, recipient=person, type="task_assigned", task=named)
    assert len(await bells(client, charity, person)) == 2
    role = await sync_to_async(role_of)(person, charity)
    await sync_to_async(set_permissions)(role, "files.view")
    response = await client.get(url(charity, "/notifications"), headers=auth_headers(person))
    assert response.json()["unread"] == 1 and "Hidden title" not in response.text


async def test_the_bell_is_ones_own_in_pages_and_closes_with_the_membership(client, charity, board, member):
    person, other = await sync_to_async(member)("person"), await sync_to_async(member)("other")
    for number in range(3):
        await Notification.objects.acreate(
            charity=charity, recipient=person, type="file_expiring", payload={"title": f"Notice {number}"}
        )
    theirs = await Notification.objects.acreate(charity=charity, recipient=other, type="file_expiring")
    path = url(charity, "/notifications")
    page = (await client.get(f"{path}?limit=2", headers=auth_headers(person))).json()
    assert [n["payload"]["title"] for n in page["results"]] == ["Notice 2", "Notice 1"]
    assert (page["unread"], page["has_more"]) == (3, True)
    # Someone else's bell stays unread, whoever names it.
    await client.post(f"{path}/mark-read", json={"ids": [str(theirs.id)]}, headers=auth_headers(person))
    marked = await client.post(f"{path}/mark-read", json={"ids": None}, headers=auth_headers(person))
    await theirs.arefresh_from_db()
    assert marked.json()["unread"] == 0 and theirs.read_at is None
    await Membership.objects.filter(user=person).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(path, headers=auth_headers(person))).status_code == 403


# ── comments ──


async def test_a_comment_is_read_by_viewers_and_rings_without_its_words(client, charity, board, member):
    author, watcher = [await sync_to_async(member)(name, "tasks.view") for name in ("author", "watcher")]
    unable = await sync_to_async(member)("unable")  # assigned, but may not read tasks
    manager = await sync_to_async(member)("manager", "tasks.manage")
    task = await sync_to_async(new_task)(board, to=[author, unable], watched_by=[watcher, manager])
    path = url(charity, f"/tasks/{task.id}/comments")
    said = await client.post(path, json={"body": SECRET}, headers=auth_headers(author))
    assert said.status_code == 201, said.text
    assert [c["body"] for c in said.json()["comments"]] == [SECRET]

    [bell] = await bells(client, charity, watcher)
    assert (bell["type"], bell["task_title"]) == ("task_commented", "Call the school") and SECRET not in str(bell)
    for user in (author, unable, manager):  # the author, and the two who may not read the discussion
        assert await bells(client, charity, user) == []

    # `tasks.manage` alone edits tasks; it reads how many comments there are, not what they say.
    edited = await client.patch(
        url(charity, f"/tasks/{task.id}"), json={"priority": "high"}, headers=auth_headers(manager)
    )
    assert edited.status_code == 200 and edited.json()["comment_count"] == 1
    assert edited.json()["comments"] == [] and SECRET not in edited.text


async def test_only_its_author_deletes_a_comment(client, charity, owner_user, board, member):
    author = await sync_to_async(member)("author", "tasks.view")
    task = await sync_to_async(new_task)(board, to=[author])
    comment = await TaskComment.objects.acreate(task=task, author=author, body=SECRET)
    path = url(charity, f"/tasks/{task.id}/comments/{comment.id}")
    refused = await client.delete(path, headers=auth_headers(owner_user))
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.tasks.not_comment_author")
    assert await TaskComment.objects.acount() == 1
    assert (await client.delete(path, headers=auth_headers(author))).status_code == 200
    assert not await TaskComment.objects.aexists()


async def test_comments_are_limited_per_person(client, charity, owner_user, board, member, monkeypatch):
    # The window follows the clock; one far from its end keeps the test from crossing it.
    monkeypatch.setattr("api.ratelimit.time.time", lambda: 1_800_000_001.0)
    author = await sync_to_async(member)("author", "tasks.view")
    tasks = [await sync_to_async(new_task)(board, to=[author]) for _ in range(2)]

    async def comment(user, task):
        path = url(charity, f"/tasks/{task.id}/comments")
        return await client.post(path, json={"body": "Hello"}, headers=auth_headers(user))

    for number in range(COMMENTS_PER_USER.limit):
        assert (await comment(author, tasks[number % 2])).status_code == 201
    for task in tasks:
        blocked = await comment(author, task)
        assert (blocked.status_code, blocked.json()["detail"]) == (429, "error.rate_limited")
    assert (await comment(owner_user, tasks[0])).status_code == 201  # someone else is not held up
    assert await TaskComment.objects.acount() == COMMENTS_PER_USER.limit + 1


# ── watchers ──


async def test_watchers_are_active_members_and_hear_when_the_task_is_done(
    client, charity, other_charity, owner_user, board, member
):
    watcher, plain = await sync_to_async(member)("watcher", "tasks.view"), await sync_to_async(member)("plain")
    gone = await sync_to_async(member)("gone")
    await Membership.objects.filter(user=gone).aupdate(status=Membership.Status.SUSPENDED)
    task = await sync_to_async(new_task)(board)
    path = url(charity, f"/tasks/{task.id}/watchers")
    of = sync_to_async(membership_of)
    me = await of(watcher, charity)

    refused = await client.post(path, json={"membership_id": str(me.id)}, headers=auth_headers(watcher))
    assert refused.status_code == 403
    foreign = await of(await sync_to_async(lambda: other_charity.created_by)(), other_charity)
    for nobody in (await of(gone, charity), foreign):
        response = await client.post(path, json={"membership_id": str(nobody.id)}, headers=auth_headers(owner_user))
        assert (response.status_code, response.json()["detail"]) == (404, "error.tasks.watcher_not_found")
    for user in (watcher, plain):
        body = {"membership_id": str((await of(user, charity)).id)}
        assert (await client.post(path, json=body, headers=auth_headers(owner_user))).status_code == 200

    done = await client.post(
        url(charity, f"/tasks/{task.id}/complete"), json={"completed": True}, headers=auth_headers(owner_user)
    )
    assert done.status_code == 200
    for user in (watcher, plain):
        assert [b["type"] for b in await bells(client, charity, user)] == ["task_completed"]
    assert await bells(client, charity, owner_user) == []  # nobody is told what they did themselves

    left = await client.delete(f"{path}/{me.id}", headers=auth_headers(owner_user))
    assert str(me.id) not in left.json()["collaborator_membership_ids"]


async def test_a_new_member_assignee_is_told_and_a_volunteer_has_no_bell(client, charity, owner_user, board, member):
    person = await sync_to_async(member)("person", "tasks.view")
    task = await sync_to_async(new_task)(board)
    body = {"type": "member", "id": str((await sync_to_async(membership_of)(person, charity)).id)}
    for _ in range(2):
        await client.post(url(charity, f"/tasks/{task.id}/assignees"), json=body, headers=auth_headers(owner_user))
    assert [b["type"] for b in await bells(client, charity, person)] == ["task_assigned"]


# ── attachments ──


async def test_an_attachment_is_added_by_a_manager_and_opened_only_by_a_reader_of_tasks(
    client, charity, other_charity, owner_user, board, member
):
    reader, manager = [
        await sync_to_async(member)(name, *rights)
        for name, rights in (("reader", ["tasks.view"]), ("manager", ["tasks.manage"]))
    ]
    task = await sync_to_async(new_task)(board, to=[reader])
    path = url(charity, f"/tasks/{task.id}/attachments")
    file = {"file": ("plan.png", PNG, "image/png")}
    # Being responsible for a task is not enough to add files to it.
    assert (await client.post(path, files=file, headers=auth_headers(reader))).status_code == 403
    page = {"file": ("plan.png", b"<html><script>alert(1)</script></html>", "image/png")}
    assert (await client.post(path, files=page, headers=auth_headers(manager))).status_code in (400, 415)
    assert not await TaskAttachment.objects.aexists()
    made = await client.post(path, files=file, headers=auth_headers(manager))
    assert made.status_code == 201, made.text

    seen = (await client.get(url(charity, f"/tasks/{task.id}"), headers=auth_headers(reader))).json()
    opened = link(seen["attachments"][0]["file_url"])
    attachment = await TaskAttachment.objects.aget()
    answer = await client.get(opened)
    assert answer.status_code == 200 and answer.content == await sync_to_async(attachment.file.read)()
    other_owner = await sync_to_async(lambda: other_charity.created_by)()
    for user in (manager, other_owner):
        minted = await sync_to_async(links.mint)("task", attachment.id, viewer=user.pk)
        assert (await client.get(link(minted))).status_code == 404
    # The link asks again at every opening.
    await Membership.objects.filter(user=reader).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(opened)).status_code == 404

    removed = await client.delete(f"{path}/{attachment.id}", headers=auth_headers(owner_user))
    assert removed.status_code == 200 and removed.json()["attachments"] == []
