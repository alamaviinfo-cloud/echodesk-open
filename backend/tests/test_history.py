"""The change history: what is written down, who reads it, and what an undo may and may not do."""

from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.beneficiaries.models import Beneficiary, BeneficiaryFeedback, BeneficiaryHousehold
from apps.history.models import ChangeLog
from apps.rbac.models import Role
from apps.surveys.models import SurveyCollector
from apps.tasks.models import TaskBoard
from apps.tenants.models import Charity
from apps.volunteers.models import Volunteer
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.survey_helpers import new_survey

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def base(charity):
    return f"/api/v1/charities/{charity.id}"


@pytest.fixture
def as_owner(owner_user):
    return auth_headers(owner_user)


async def _entries(client, base, headers, **params):
    answer = await client.get(f"{base}/history", params=params, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()["results"]


async def _undo(client, base, headers, entry, **body):
    return await client.post(f"{base}/history/{entry['id']}/revert", json=body, headers=headers)


async def _board(client, base, headers, name="Winter"):
    made = await client.post(f"{base}/task-boards", json={"name": name}, headers=headers)
    assert made.status_code == 201, made.text
    return made.json()["id"]


# ── What is written down ─────────────────────────────────────────────────────


async def test_a_change_is_kept_with_who_and_what(client, base, as_owner, owner_user):
    board = await _board(client, base, as_owner)
    await client.patch(f"{base}/task-boards/{board}", json={"name": "Spring"}, headers=as_owner)
    entry = (await _entries(client, base, as_owner, object_id=board))[0]
    assert (entry["action"], entry["actor"]["id"]) == ("update", str(owner_user.pk))
    assert [(c["field"], c["old"], c["new"]) for c in entry["changes"]] == [("name", "Winter", "Spring")]


async def test_every_entry_has_a_readable_name(client, charity, base, as_owner, owner_user, member_user):
    """A title in several languages gives one of them, a record without a name says what it is."""

    def change():
        switch_modules(charity, surveys=True)
        survey = new_survey(charity, owner_user)
        return survey, SurveyCollector.objects.create(survey=survey, user=member_user)

    survey, collector = await sync_to_async(change)()
    one = (await _entries(client, base, as_owner, object_id=str(survey.pk)))[0]
    assert one["object_repr"] == "Household survey"
    other = (await _entries(client, base, as_owner, object_id=str(collector.pk)))[0]
    assert (other["object_repr"], other["root"]["repr"]) == ("survey collector", "Household survey")


async def test_sensitive_values_are_never_kept(client, charity, base, as_owner):
    await sync_to_async(switch_modules)(charity, volunteers=True)

    def change():
        person = Volunteer.objects.create(
            charity=charity, first_name="Deniz", last_name="Example", national_id_number="TEST-0001", gender="female"
        )
        person.national_id_number = "TEST-0002"
        person.save()
        pk = str(person.pk)
        person.delete()
        return pk

    pk = await sync_to_async(change)()
    rows = [row async for row in ChangeLog.objects.filter(object_id=pk)]
    assert len(rows) >= 2
    kept = "".join(f"{row.changes}{row.snapshot}" for row in rows)
    assert "TEST-000" not in kept and "female" not in kept
    assert any("national_id_number" in row.hidden_fields for row in rows)
    entries = await _entries(client, base, as_owner, object_id=pk)
    assert "TEST-000" not in str(entries)


async def _volunteer(charity, status):
    await sync_to_async(switch_modules)(charity, volunteers=True)
    return await Volunteer.objects.acreate(
        charity=charity,
        first_name="Deniz",
        last_name="Example",
        city="Oldtown",
        status=status,
        volunteer_type="continuous",
    )


async def test_the_history_does_not_give_the_risk_status_away(client, charity, base, make_user):
    """Without `volunteers.view_risk` the volunteer reads "inactive"; no row may say or hint otherwise."""
    person = await _volunteer(charity, Volunteer.Status.INACTIVE)
    person.approved_at = timezone.now() - timedelta(days=200)
    await person.asave(update_fields=["approved_at"])
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "volunteers.view")
    headers = auth_headers(viewer)
    params = {"root_model": "volunteers.Volunteer", "root_id": str(person.pk)}
    before = await _entries(client, base, headers, **params)

    refreshed = await client.post(f"{base}/volunteers/{person.pk}/refresh-status", headers=headers)
    assert refreshed.json()["status"] == "inactive"
    await person.arefresh_from_db()
    assert person.status == Volunteer.Status.RISK
    assert await _entries(client, base, headers, **params) == before

    # Deleting and creating keep every other value of the record.
    await person.adelete()
    rows = [row async for row in ChangeLog.objects.filter(object_id=params["root_id"])]
    assert {"create", "update", "delete"} == {row.action for row in rows}
    assert not any("status" in (row.changes or {}) or "status" in (row.snapshot or {}) for row in rows)


async def test_an_undo_neither_shows_nor_moves_a_volunteers_status(client, charity, base, as_owner):
    person = await _volunteer(charity, Volunteer.Status.INACTIVE)
    url = f"{base}/volunteers/{person.pk}"
    assert (await client.patch(url, json={"city": "Newtown"}, headers=as_owner)).status_code == 200
    (edit, _) = await _entries(client, base, as_owner, object_id=str(person.pk))
    await Volunteer.objects.filter(pk=person.pk).aupdate(status=Volunteer.Status.RISK)

    undone = await _undo(client, base, as_owner, edit)
    assert undone.status_code == 200, undone.text
    assert undone.json()["lost_fields"] == []
    await person.arefresh_from_db()
    assert (person.city, person.status) == ("Oldtown", Volunteer.Status.RISK)
    latest = (await _entries(client, base, as_owner, object_id=str(person.pk)))[0]
    assert ([c["field"] for c in latest["changes"]], latest["hidden_fields"]) == (["city"], [])


async def test_a_status_move_is_undone_by_another_move_only(client, charity, base, as_owner):
    """Its history row keeps the date of the move; putting back the date alone would leave half a move."""
    person = await _volunteer(charity, Volunteer.Status.INACTIVE)
    moved = await client.post(
        f"{base}/volunteers/{person.pk}/transition", json={"to_status": "active"}, headers=as_owner
    )
    assert moved.status_code == 200, moved.text
    entry = (await _entries(client, base, as_owner, object_id=str(person.pk)))[0]
    assert ([c["field"] for c in entry["changes"]], entry["hidden_fields"]) == (["activated_at"], ["status"])
    assert (entry["revertable"], entry["can_revert"]) == (False, False)
    refused = await _undo(client, base, as_owner, entry, force=True)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.history.not_revertable")
    await person.arefresh_from_db()
    assert person.status == Volunteer.Status.ACTIVE and person.activated_at is not None


@pytest.fixture
def complaint(charity):
    """A sensitive complaint about a person, moved to another person and household afterwards."""

    def about(name):
        household = BeneficiaryHousehold.objects.create(charity=charity, code=f"HH-{name}", head_name=f"{name} head")
        person = Beneficiary.objects.create(charity=charity, household=household, first_name=name, last_name="Person")
        return {"beneficiary": person, "household": household}

    row = BeneficiaryFeedback.objects.create(
        charity=charity, type="complaint", subject="Shouted at", message="Text", is_sensitive=True, **about("Firstname")
    )
    for name, value in about("Secondname").items():
        setattr(row, name, value)
    row.subject = "Shouted at twice"
    row.save()
    return row


async def test_the_history_names_neither_a_complaint_nor_whom_it_is_about(
    client, charity, base, as_owner, make_user, complaint
):
    """`history.view_all` alone does not open what `beneficiaries.feedback` or `view_sensitive` opens."""
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", "history.view_all")
    pk = str(complaint.pk)
    stored = [row async for row in ChangeLog.objects.filter(object_id=pk)]
    assert "Shouted" not in "".join(f"{r.object_repr}{r.root_repr}{r.changes}{r.snapshot}" for r in stored)
    for headers in (auth_headers(reader), as_owner):
        (moved, made) = await _entries(client, base, headers, object_id=pk)
        assert {made["object_repr"], moved["object_repr"], moved["root"]["repr"]} == {"complaint"}
        assert moved["changes"] == [] and moved["hidden_fields"] == ["beneficiary", "household", "subject"]
        shown = f"{moved}{made}"
        assert not any(word in shown for word in ("Firstname", "Secondname", str(complaint.beneficiary_id)))
        assert await _entries(client, base, headers, model="beneficiaries.BeneficiaryFeedback", q="Shouted") == []


async def test_an_undo_never_takes_the_sensitive_mark_off_a_complaint(client, base, as_owner, complaint):
    def mark(value):
        complaint.is_sensitive, complaint.category = value, f"category {value}"
        complaint.save()

    await sync_to_async(mark)(False)
    await sync_to_async(mark)(True)
    entry = (await _entries(client, base, as_owner, object_id=str(complaint.pk)))[0]
    assert ([c["field"] for c in entry["changes"]], entry["hidden_fields"]) == (["is_sensitive"], ["category"])
    assert (entry["revertable"], entry["can_revert"]) == (False, False)
    refused = await _undo(client, base, as_owner, entry, force=True)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.history.not_revertable")
    await complaint.arefresh_from_db()
    assert (complaint.is_sensitive, complaint.category) == (True, "category True")


async def test_an_undo_changes_no_complaint_that_is_closed_to_the_person(client, charity, base, make_user, complaint):
    """An editor's own change from before the mark was set: once it is, only who handles complaints undoes it."""
    await BeneficiaryFeedback.objects.filter(pk=complaint.pk).aupdate(is_sensitive=False)
    rights = ("beneficiaries.view", "beneficiaries.edit", "history.view_all", "history.revert")
    editor = auth_headers(await sync_to_async(member_with)(charity, make_user, "editor@example.org", *rights))
    path = f"{base}/feedback/{complaint.pk}"
    assert (await client.patch(path, json={"status": "in_review"}, headers=editor)).status_code == 200
    await BeneficiaryFeedback.objects.filter(pk=complaint.pk).aupdate(is_sensitive=True)
    entry = (await _entries(client, base, editor, object_id=str(complaint.pk)))[0]
    refused = await _undo(client, base, editor, entry, force=True)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.history.not_revertable")
    await complaint.arefresh_from_db()
    assert complaint.status == "in_review"


async def test_the_reason_someone_left_is_not_in_the_history(client, charity, base, as_owner):
    """It is free text that the record shows only with a stronger permission than the history asks for."""
    volunteer = await _volunteer(charity, Volunteer.Status.ACTIVE)
    person = await Beneficiary.objects.acreate(charity=charity, code="B-1", first_name="A", status="registered")
    for path, step in ((f"volunteers/{volunteer.pk}", "leaved"), (f"beneficiaries/{person.pk}", "archived")):
        body = {"to_status": step, "note": "Private words"}
        moved = await client.post(f"{base}/{path}/transition", json=body, headers=as_owner)
        assert moved.status_code == 200, moved.text
        entries = await _entries(client, base, as_owner, object_id=str(path.split("/")[1]))
        assert "leaved_reason" in entries[0]["hidden_fields"] and "Private words" not in str(entries)


# ── Undo ─────────────────────────────────────────────────────────────────────


async def test_undoing_a_change_and_the_undo(client, base, as_owner):
    board = await _board(client, base, as_owner)
    await client.patch(f"{base}/task-boards/{board}", json={"name": "Spring"}, headers=as_owner)
    (entry, _) = await _entries(client, base, as_owner, object_id=board)
    assert (await _undo(client, base, as_owner, entry)).json()["reverted"] == 1
    assert (await TaskBoard.objects.aget(pk=board)).name == "Winter"

    again = await _undo(client, base, as_owner, entry)
    assert (again.status_code, again.json()["detail"]) == (409, "error.history.already_reverted")
    latest = (await _entries(client, base, as_owner, object_id=board))[0]
    assert latest["revert_of"] == entry["id"]
    assert (await _undo(client, base, as_owner, latest)).status_code == 200
    assert (await TaskBoard.objects.aget(pk=board)).name == "Spring"


async def test_an_undo_does_not_silently_drop_later_changes(client, base, as_owner):
    board = await _board(client, base, as_owner)
    for name in ("Spring", "Summer"):
        await client.patch(f"{base}/task-boards/{board}", json={"name": name}, headers=as_owner)
    older = (await _entries(client, base, as_owner, object_id=board))[1]
    refused = await _undo(client, base, as_owner, older)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.history.conflict")
    assert (await TaskBoard.objects.aget(pk=board)).name == "Summer"
    assert (await _undo(client, base, as_owner, older, force=True)).status_code == 200
    assert (await TaskBoard.objects.aget(pk=board)).name == "Winter"


async def test_a_deleted_record_comes_back_with_its_id(client, base, as_owner):
    board = await _board(client, base, as_owner)
    label = await client.post(f"{base}/task-labels", json={"name": "Urgent", "color": "#aa0000"}, headers=as_owner)
    assert (await client.delete(f"{base}/task-labels/{label.json()['id']}", headers=as_owner)).status_code == 204
    entry = (await _entries(client, base, as_owner, object_id=label.json()["id"]))[0]
    assert (await _undo(client, base, as_owner, entry)).status_code == 200
    listed = await client.get(f"{base}/task-labels", headers=as_owner)
    assert [row["id"] for row in listed.json()] == [label.json()["id"]]
    assert board


async def test_undoing_a_whole_request(client, charity, base, as_owner):
    """Everything one request changed is undone together."""
    made = await client.post(
        f"{base}/households", json={"head_name": "Example family", "region": "North"}, headers=as_owner
    )
    assert made.status_code == 201, made.text
    (entry,) = await _entries(client, base, as_owner, object_id=made.json()["id"])
    url = f"{base}/history/requests/{entry['request_id']}/revert"
    assert (await client.post(url, json={}, headers=as_owner)).json()["reverted"] >= 1
    assert not await BeneficiaryHousehold.objects.filter(pk=made.json()["id"]).aexists()


@pytest.mark.parametrize("whole_request", [False, True])
async def test_an_undo_never_deletes_the_organization(client, make_user, seed_permissions, whole_request):
    """The history of a new organization starts with its own creation; undoing that would take everything with it."""
    admin = await sync_to_async(make_user)(email="platform@example.org", is_superuser=True, is_staff=True)
    owner = await sync_to_async(make_user)(email="founder@example.org")
    body = {"name": "River Aid", "owner_email": owner.email}
    made = await client.post("/api/v1/charities", json=body, headers=auth_headers(admin))
    pk = made.json()["charity"]["id"]
    base, headers = f"/api/v1/charities/{pk}", auth_headers(owner)
    (entry,) = [e for e in await _entries(client, base, headers, model="tenants.Charity") if e["action"] == "create"]
    assert (entry["revertable"], entry["can_revert"]) == (False, False)
    if whole_request:
        url = f"{base}/history/requests/{entry['request_id']}/revert"
        refused = await client.post(url, json={"force": True}, headers=headers)
    else:
        refused = await _undo(client, base, headers, entry, force=True)
    assert await Charity.objects.filter(pk=pk).aexists()
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.history.not_revertable")
    assert await TaskBoard.objects.filter(charity_id=pk).acount() == 1


async def test_undoing_a_module_switch_works_at_once(client, charity, base, as_owner):
    await client.put(f"{base}/modules/surveys", json={"enabled": False}, headers=as_owner)
    assert (await client.get(f"{base}/surveys", headers=as_owner)).status_code == 403
    (entry,) = await _entries(client, base, as_owner, model="tenants.Charity", action="update")
    assert (await _undo(client, base, as_owner, entry)).status_code == 200
    assert (await client.get(f"{base}/surveys", headers=as_owner)).status_code == 200


# ── Who ──────────────────────────────────────────────────────────────────────


async def test_people_undo_their_own_changes_and_only_reverters_those_of_others(
    client, charity, base, as_owner, make_user
):
    editor = await sync_to_async(member_with)(
        charity, make_user, "editor@example.org", "tasks.view", "tasks.manage", "tasks.manage_boards"
    )
    reverter = await sync_to_async(member_with)(
        charity, make_user, "reverter@example.org", "history.view_all", "history.revert"
    )
    board = await _board(client, base, as_owner)
    await client.patch(f"{base}/task-boards/{board}", json={"name": "Spring"}, headers=as_owner)
    owners = (await _entries(client, base, as_owner, object_id=board))[0]
    refused = await _undo(client, base, auth_headers(editor), owners)
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.auth.permission_denied")

    await client.patch(f"{base}/task-boards/{board}", json={"name": "Summer"}, headers=auth_headers(editor))
    own = (await _entries(client, base, auth_headers(editor), mine=True))[0]
    assert (await _undo(client, base, auth_headers(editor), own)).status_code == 200
    # `history.revert` alone opens no board the person may not see.
    hidden = await _undo(client, base, auth_headers(reverter), owners)
    assert (hidden.status_code, hidden.json()["detail"]) == (404, "error.history.not_found")
    await sync_to_async(lambda: _add(charity, reverter, "tasks.view"))()
    assert (await _undo(client, base, auth_headers(reverter), owners)).status_code == 200


def _add(charity, user, codename):
    from apps.rbac.models import Permission

    Role.objects.get(charity=charity, name=f"Role of {user.email}").permissions.add(
        Permission.objects.get(codename=codename)
    )


async def test_the_whole_history_needs_its_permission_and_a_record_its_own(client, charity, base, as_owner, make_user):
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", "beneficiaries.view")
    headers = auth_headers(reader)
    made = await client.post(f"{base}/households", json={"head_name": "Example family"}, headers=as_owner)
    household = {"root_model": "beneficiaries.BeneficiaryHousehold", "root_id": made.json()["id"]}
    board = {"root_model": "tasks.TaskBoard", "root_id": await _board(client, base, as_owner)}
    for params in ({}, board, {"root_model": "orphans.OrphanFile", "root_id": "1"}):
        assert (await client.get(f"{base}/history", params=params, headers=headers)).status_code == 403
    assert len(await _entries(client, base, headers, **household)) == 1
    assert await _entries(client, base, headers, mine=True) == []


async def test_another_organizations_entry_is_not_found(client, base, as_owner, other_charity):
    entry = await ChangeLog.objects.filter(charity=other_charity).afirst()
    if entry is None:
        await TaskBoard.objects.acreate(charity=other_charity, name="Theirs")
        entry = await ChangeLog.objects.filter(charity=other_charity).afirst()
    refused = await _undo(client, base, as_owner, {"id": entry.pk}, force=True)
    assert (refused.status_code, refused.json()["detail"]) == (404, "error.history.not_found")
    listed = await _entries(client, base, as_owner, limit=100)
    assert str(entry.pk) not in {row["id"] for row in listed}


def test_every_undoable_area_has_an_access_rule():
    from api.history.access import MODULE_EDIT_PERMISSIONS
    from apps.history.registry import TRACKED

    assert {spec.module for spec in TRACKED if spec.revertable} <= set(MODULE_EDIT_PERMISSIONS)
    # Child files keep their own log; nothing of them is read or undone here.
    assert not [spec.model for spec in TRACKED if spec.model.startswith(("orphans.", "photo_import."))]
