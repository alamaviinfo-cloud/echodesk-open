"""Boards and tasks: the ordinary work of a task, and who may change what."""

from datetime import date

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.tasks.models import Task, TaskBoard, TaskLabel
from apps.volunteers.models import Volunteer
from tests.conftest import auth_headers
from tests.people import member_with
from tests.task_helpers import membership_of, new_board, new_task, url

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def board(charity):
    return new_board(charity)


@pytest.fixture
def volunteer(charity):
    return Volunteer.objects.create(
        charity=charity, code="V-1", first_name="Helper", last_name="Example", email="helper@example.org"
    )


# ── boards ──


async def test_a_viewer_reads_boards_and_changes_nothing(client, charity, board, make_user, outsider_user):
    task = await sync_to_async(new_task)(board)
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "tasks.view")
    one, own = f"/task-boards/{board.id}", f"/tasks/{task.id}"
    for path in ("/task-boards", one, f"{one}/people", f"{one}/export.ics", own):
        assert (await client.get(url(charity, path))).status_code == 401
        assert (await client.get(url(charity, path), headers=auth_headers(outsider_user))).status_code == 403
        assert (await client.get(url(charity, path), headers=auth_headers(viewer))).status_code == 200, path
    for method, path, body in (
        ("POST", "/task-boards", {"name": "New"}),
        ("PATCH", one, {"name": "New"}),
        ("DELETE", one, None),
        ("POST", f"{one}/sections", {"name": "New"}),
        ("POST", f"{one}/reorder-tasks", {"section_id": None, "task_ids": [str(task.id)]}),
        ("POST", f"{one}/custom-fields", {"name": "New", "field_type": "text"}),
        ("POST", "/task-labels", {"name": "New"}),
        ("POST", "/tasks", {"board_id": str(board.id), "title": "New"}),
        ("PATCH", own, {"title": "New"}),
        ("DELETE", own, None),
        ("POST", f"{own}/duplicate", None),
        ("POST", "/tasks/bulk", {"ids": [str(task.id)], "action": "delete"}),
        # Seeing a task is not being responsible for it.
        ("POST", f"{own}/complete", {"completed": True}),
        ("POST", f"{own}/comments", {"body": "New"}),
    ):
        response = await client.request(method, url(charity, path), json=body, headers=auth_headers(viewer))
        assert response.status_code == 403, (method, path)
    await task.arefresh_from_db()
    assert (task.title, task.is_completed) == ("Call the school", False)
    assert await TaskBoard.objects.acount() == 1 and await Task.objects.acount() == 1


async def test_a_board_from_start_to_archive(client, charity, owner_user):
    headers = auth_headers(owner_user)
    board = (await client.post(url(charity, "/task-boards"), json={"name": "Office"}, headers=headers)).json()
    path = f"/task-boards/{board['id']}"
    section = (await client.post(url(charity, f"{path}/sections"), json={"name": "Week"}, headers=headers)).json()
    task = await client.post(
        url(charity, "/tasks"),
        json={"board_id": board["id"], "section_id": section["id"], "title": "Survives"},
        headers=headers,
    )
    assert task.status_code == 201, task.text
    # A deleted section leaves its tasks on the board.
    gone = await client.delete(url(charity, f"{path}/sections/{section['id']}"), headers=headers)
    assert gone.status_code == 204
    assert (await Task.objects.aget(id=task.json()["id"])).section_id is None

    archived = await client.patch(url(charity, path), json={"is_archived": True}, headers=headers)
    assert archived.json()["is_archived"] is True
    assert (await client.get(url(charity, "/task-boards"), headers=headers)).json() == []
    every = await client.get(url(charity, "/task-boards?include_archived=true"), headers=headers)
    assert [b["id"] for b in every.json()] == [board["id"]]


async def test_ordering_moves_only_the_boards_own_tasks(client, charity, other_charity, owner_user, board):
    first, second = [await sync_to_async(new_task)(board, title) for title in ("First", "Second")]
    foreign = await sync_to_async(lambda: new_task(new_board(other_charity), sort_order=7))()
    section = await board.sections.acreate(name="Next")
    response = await client.post(
        url(charity, f"/task-boards/{board.id}/reorder-tasks"),
        json={"section_id": str(section.id), "task_ids": [str(foreign.id), str(second.id), str(first.id)]},
        headers=auth_headers(owner_user),
    )
    assert response.status_code == 204
    for task, order in ((second, 1), (first, 2)):
        await task.arefresh_from_db()
        assert (task.sort_order, task.section_id) == (order, section.id)
    await foreign.arefresh_from_db()
    assert (foreign.sort_order, foreign.section_id) == (7, None)


# ── tasks ──


async def test_a_task_with_people_a_volunteer_and_one_level_of_subtasks(
    client, charity, owner_user, member_user, member_membership, board, volunteer
):
    headers = auth_headers(owner_user)
    made = await client.post(
        url(charity, "/tasks"),
        json={
            "board_id": str(board.id), "title": "Winter list", "priority": "high", "due_date": "2026-08-01",
            "member_assignee_ids": [str(member_membership.id)], "volunteer_assignee_ids": [str(volunteer.id)],
        },
        headers=headers,
    )  # fmt: skip
    assert made.status_code == 201, made.text
    body = made.json()
    assert sorted(a["type"] for a in body["assignees"]) == ["member", "volunteer"]
    assert {a["type"] for a in body["activity"]} == {"created", "assigned"}

    async def subtask(parent_id):
        new = {"board_id": str(board.id), "parent_id": parent_id, "title": "Part"}
        return await client.post(url(charity, "/tasks"), json=new, headers=headers)

    part = await subtask(body["id"])
    assert part.status_code == 201
    deeper = await subtask(part.json()["id"])
    assert (deeper.status_code, deeper.json()["detail"]) == (422, "error.tasks.subtask_depth")

    one = url(charity, f"/tasks/{body['id']}")
    again = await client.post(
        f"{one}/assignees", json={"type": "member", "id": str(member_membership.id)}, headers=headers
    )
    assert len(again.json()["assignees"]) == 2  # assigned once, however often it is asked
    left = await client.delete(f"{one}/assignees/volunteer/{volunteer.id}", headers=headers)
    assert [a["type"] for a in left.json()["assignees"]] == ["member"]
    assert [s["title"] for s in left.json()["subtasks"]] == ["Part"]


async def test_references_to_another_organization_are_refused(client, charity, other_charity, owner_user, board):
    def foreign():
        theirs = new_board(other_charity)
        other_owner = other_charity.created_by
        return {
            "board_id": theirs.id, "parent_id": new_task(theirs).id, "section_id": theirs.sections.create(name="S").id,
            "label_ids": [TaskLabel.objects.create(charity=other_charity, name="L").id],
            "member_assignee_ids": [membership_of(other_owner, other_charity).id],
            "volunteer_assignee_ids": [
                Volunteer.objects.create(charity=other_charity, code="V-9", first_name="A", last_name="B").id
            ],
        }  # fmt: skip

    ids = await sync_to_async(foreign)()
    for field, value in ids.items():
        value = [str(v) for v in value] if isinstance(value, list) else str(value)
        body = {"board_id": str(board.id), "title": "New", field: value}
        response = await client.post(url(charity, "/tasks"), json=body, headers=auth_headers(owner_user))
        assert response.status_code == 404, field
    assert not await Task.objects.filter(charity=charity).aexists()


async def test_the_person_responsible_finishes_and_reopens_their_task_without_manage(
    client, charity, member_user, member_membership, board
):
    task = await sync_to_async(new_task)(board, to=[member_user])
    path = url(charity, f"/tasks/{task.id}/complete")
    done = (await client.post(path, json={"completed": True}, headers=auth_headers(member_user))).json()
    assert done["is_completed"] and done["completed_at"] and done["completed_by_name"]
    opened = (await client.post(path, json={"completed": False}, headers=auth_headers(member_user))).json()
    assert not opened["is_completed"] and opened["completed_at"] is None
    assert {"completed", "reopened"} <= {a["type"] for a in opened["activity"]}


async def test_a_finished_recurring_task_opens_its_next_one_once(client, charity, owner_user, member_user, board,
                                                                 member_membership):  # fmt: skip
    make = sync_to_async(new_task)
    weekly = await make(board, "Report", to=[member_user], recurrence="weekly", due_date=date(2026, 6, 15))
    monthly = await make(board, "Rent", recurrence="monthly", due_date=date(2026, 12, 31))
    for task in (weekly, weekly, monthly):
        path = url(charity, f"/tasks/{task.id}/complete")
        assert (await client.post(path, json={"completed": True}, headers=auth_headers(owner_user))).status_code == 200
    following = {t.title: t async for t in Task.objects.filter(is_completed=False)}
    assert await Task.objects.acount() == 4
    assert (following["Report"].due_date, following["Rent"].due_date) == (date(2026, 6, 22), date(2027, 1, 28))
    assert await following["Report"].assignments.acount() == 1


async def test_a_volunteers_finished_task_counts_as_their_activity(client, charity, owner_user, board, volunteer):
    await Volunteer.objects.filter(id=volunteer.id).aupdate(status="inactive", approved_at=timezone.now())
    task = await sync_to_async(new_task)(board, to=[volunteer])
    path = url(charity, f"/tasks/{task.id}/complete")
    await client.post(path, json={"completed": True}, headers=auth_headers(owner_user))
    await volunteer.arefresh_from_db()
    assert volunteer.last_activity_at is not None and volunteer.status == "active"


async def test_a_blocking_task_is_named_and_never_the_task_itself(client, charity, owner_user, board):
    first, second = [await sync_to_async(new_task)(board, title) for title in ("First", "Second")]
    path = url(charity, f"/tasks/{second.id}/dependencies")
    added = await client.post(path, json={"blocked_by_id": str(first.id)}, headers=auth_headers(owner_user))
    assert [b["title"] for b in added.json()["blocked_by"]] == ["First"]
    itself = await client.post(path, json={"blocked_by_id": str(second.id)}, headers=auth_headers(owner_user))
    assert (itself.status_code, itself.json()["detail"]) == (422, "error.tasks.self_dependency")


async def test_custom_values_are_checked_against_the_boards_fields(client, charity, owner_user, board):
    headers = auth_headers(owner_user)
    field = await client.post(
        url(charity, f"/task-boards/{board.id}/custom-fields"),
        json={"name": "Code", "field_type": "select", "options": ["K-1", "K-2"]},
        headers=headers,
    )
    key, task = field.json()["id"], await sync_to_async(new_task)(board)

    async def write(values):
        return await client.patch(url(charity, f"/tasks/{task.id}"), json={"custom_values": values}, headers=headers)

    assert (await write({key: "K-1"})).json()["custom_values"] == {key: "K-1"}
    assert (await write({key: "K-3"})).status_code == 422
    assert (await write({str(board.id): "K-1"})).status_code == 404
    await task.arefresh_from_db()
    assert task.custom_values == {key: "K-1"}


async def test_bulk_changes_touch_only_the_organizations_tasks(client, charity, other_charity, owner_user, board):
    mine = await sync_to_async(new_task)(board)
    foreign = await sync_to_async(lambda: new_task(new_board(other_charity)))()
    ids = [str(mine.id), str(foreign.id)]
    for action in ("complete", "delete"):
        response = await client.post(
            url(charity, "/tasks/bulk"), json={"ids": ids, "action": action}, headers=auth_headers(owner_user)
        )
        assert response.json() == {"affected": 1}
    await foreign.arefresh_from_db()
    assert not foreign.is_completed and [t.id async for t in Task.objects.all()] == [foreign.id]


async def test_an_edit_of_a_stale_copy_keeps_what_someone_else_changed(charity, owner_user, board):
    from api.tasks import services

    def race():
        task = new_task(board, description="Old")
        stale = Task.objects.get(pk=task.pk)
        services._set_completed_sync(task, True, owner_user)
        services._update_task_sync(charity.id, stale, {"description": "New"}, owner_user)
        return Task.objects.get(pk=task.pk)

    after = await sync_to_async(race)()
    assert (after.description, after.is_completed) == ("New", True)


# ── one's own list ──


async def test_my_tasks_and_their_counts_hold_ones_own_work_once(
    client, charity, member_user, member_membership, board
):
    def rows():
        new_task(board, "Late", to=[member_user], due_date=date(2026, 10, 1))
        new_task(board, "Today", to=[member_user], watched_by=[member_user], due_date=date(2026, 10, 21))
        new_task(board, "Watched", watched_by=[member_user])
        new_task(board, "Done", to=[member_user], due_date=date(2026, 10, 1), is_completed=True)
        new_task(board, "Someone else's", due_date=date(2026, 10, 1))

    await sync_to_async(rows)()
    headers = auth_headers(member_user)
    counts = await client.get(url(charity, "/my-tasks/counts?today=2026-10-21"), headers=headers)
    assert counts.json() == {"open": 3, "overdue": 1, "today": 1}
    mine = (await client.get(url(charity, "/my-tasks"), headers=headers)).json()
    assert sorted(t["title"] for t in mine["results"]) == ["Late", "Today", "Watched"]


async def test_the_calendar_file_escapes_titles(client, charity, owner_user, board):
    await sync_to_async(new_task)(board, "Visit; school\nEND:VCALENDAR", due_date=date(2026, 7, 1))
    response = await client.get(url(charity, f"/task-boards/{board.id}/export.ics"), headers=auth_headers(owner_user))
    lines = response.text.split("\r\n")
    assert "DTSTART;VALUE=DATE:20260701" in lines and "SUMMARY:Visit\\; school\\nEND:VCALENDAR" in lines
    assert lines.count("END:VCALENDAR") == 1
