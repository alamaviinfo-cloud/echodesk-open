"""Child files: who reads and edits them, codes and classes, the sealed parts, the duplicate guard, the books."""

import io
import json
import uuid
from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async
from openpyxl import load_workbook

from apps.assessments.models import AssessmentMember, AssessmentRound, HouseholdAssessment
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans import classify
from apps.orphans.models import OrphanAccessLog, OrphanCareChange, OrphanChange, OrphanFile, OrphanSettings
from apps.orphans.waiting import waiting_list
from apps.rbac.models import Role, RoleAssignment
from apps.tenants.models import Membership
from tests.child_files import (
    BROTHER,
    PROGRAM,
    TEAM,
    astaff,
    make_file,
    modules_on,
    new_household,
    payload,
    send,
    staff_with,
    url,
)
from tests.conftest import auth_headers
from tests.people import switch_modules

pytestmark = pytest.mark.django_db(transaction=True)

REFERENCE = "error.isolation.invalid_reference"


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM)


@pytest.fixture
def household(charity):
    return new_household(charity)


# ── rules ──


@pytest.mark.parametrize(
    ("father", "mother", "label", "groups"),
    [
        ("deceased", "deceased", "double", ("paternal", "double")),
        ("deceased", "alive", "paternal", ("paternal",)),
        ("missing", "detained", "both_missing", ("father_missing", "both_missing")),
        ("detained", "deceased", "father_missing", ("maternal", "father_missing")),
        ("alive", "deceased", "maternal", ("maternal",)),
        ("abandoned", "alive", "abandoned", ("abandoned",)),
        ("alive", "alive", "none", ()),
        ("unknown", "missing", "none", ()),
    ],
)
def test_the_class_and_the_programme_groups_come_from_the_parents(father, mother, label, groups):
    assert classify.orphan_class(father, mother) == label
    assert classify.matching_classes(father, mother) == groups


def test_the_planned_exit_is_the_end_of_the_school_year_after_the_exit_age():
    rules = OrphanSettings(exit_age=18, exit_at_school_year_end=True, school_year_end_month=6, school_year_end_day=30)
    assert classify.planned_exit_date(date(2010, 3, 1), rules) == date(2028, 6, 30)
    assert classify.planned_exit_date(date(2010, 9, 1), rules) == date(2029, 6, 30)
    rules.exit_at_school_year_end = False
    assert classify.planned_exit_date(date(2012, 2, 29), rules) == date(2030, 2, 28)


# ── who gets in ──


async def test_the_module_is_off_until_an_organization_switches_it_on(client, charity, staff):
    await sync_to_async(switch_modules)(charity, orphans=False)
    assert (await send(client, "GET", charity, staff)).status_code == 403
    await sync_to_async(switch_modules)(charity, orphans=True)
    assert (await send(client, "GET", charity, staff)).status_code == 200


async def test_the_broad_member_role_and_other_organizations_get_nothing(
    client, charity, other_charity, staff, household, make_user
):
    made = await make_file(client, charity, staff, household)
    await sync_to_async(modules_on)(other_charity)

    def member():
        user = make_user(email="member-role@example.org")
        membership = Membership.objects.create(user=user, charity=charity, status=Membership.Status.ACTIVE)
        RoleAssignment.objects.create(membership=membership, role=Role.objects.get(charity=charity, name="Member"))
        return user

    plain = await sync_to_async(member)()
    stranger = await astaff(other_charity, make_user, "stranger@example.org", *TEAM)
    paths = ("", f"/{made['id']}", "/open-items", f"/{made['id']}/documents", f"/{made['id']}/history", "/tasks")
    for path in paths:
        assert (await client.get(url(charity, path))).status_code == 401, path
        for user in (plain, stranger):
            assert (await send(client, "GET", charity, user, path)).status_code == 403, path
    # The same file asked for through their own organization is an unknown file.
    assert (await send(client, "GET", other_charity, stranger, f"/{made['id']}")).status_code == 404


async def test_each_action_needs_its_own_permission(client, charity, staff, household, make_user):
    made = await make_file(client, charity, staff, household)
    reader = await astaff(charity, make_user, "reader@example.org", PROGRAM)
    file = f"/{made['id']}"
    assert (await send(client, "GET", charity, reader, file)).status_code == 200
    refused = [
        ("POST", "", payload(household)),
        ("PATCH", file, {"grade": "3"}),
        ("DELETE", file, None),
        ("POST", f"{file}/identity", None),
        ("POST", f"{file}/health", None),
        ("POST", f"{file}/status", {"status": "active"}),
        ("POST", f"{file}/submit", {}),
        ("PUT", "/settings", {"exit_age": 17}),
        ("GET", "/export.xlsx", None),
        ("GET", "/imports", None),
        ("GET", "/protection", None),
        ("POST", "/duplicate-check", {}),
    ]
    for method, path, body in refused:
        answer = await send(client, method, charity, reader, path, body)
        assert answer.status_code == 403, (method, path, answer.text)
    assert (await OrphanFile.objects.aget(id=made["id"])).grade == ""


async def test_a_field_worker_edits_only_the_files_they_are_responsible_for(
    client, charity, staff, household, make_user
):
    worker = await astaff(charity, make_user, "field@example.org", PROGRAM, "orphans.edit_assigned")
    mine = await make_file(client, charity, staff, household, responsible_worker_id=str(worker.id))
    other = await make_file(client, charity, staff, household, child=BROTHER)
    assert (await send(client, "PATCH", charity, worker, f"/{mine['id']}", {"grade": "3"})).status_code == 200
    assert (await send(client, "PATCH", charity, worker, f"/{other['id']}", {"grade": "3"})).status_code == 403
    # Nor may they hand a file on or open a new one.
    handed = await send(client, "PATCH", charity, worker, f"/{mine['id']}", {"responsible_worker_id": None})
    assert handed.status_code == 403
    assert (await send(client, "POST", charity, worker, "", payload(household))).status_code == 403


# ── create and edit ──


async def test_create_gives_a_number_the_class_and_the_siblings(client, charity, staff, household):
    made = await make_file(
        client, charity, staff, household, father_status="missing", identity={"id_number": "TEST 0001"}
    )
    assert made["file_number"] == "CF-000001" and made["status"] == "candidate"
    assert (made["orphan_class"], made["class_accepted"]) == ("father_missing", True)
    assert made["planned_exit_date"] == "2034-06-30"
    # The sealed parts are only announced, never sent.
    assert made["identity_hidden"] and made["health_hidden"]
    assert "id_number" not in made and "TEST0001" not in json.dumps(made)
    second = await make_file(client, charity, staff, household, child=BROTHER)
    assert second["file_number"] == "CF-000002"
    assert [sibling["file_number"] for sibling in second["siblings"]] == ["CF-000001"]


async def test_a_number_is_never_given_twice(client, charity, staff, household):
    first = await make_file(client, charity, staff, household)
    assert (await send(client, "DELETE", charity, staff, f"/{first['id']}")).status_code == 204
    second = await make_file(client, charity, staff, household, child=BROTHER)
    assert second["file_number"] == "CF-000002"


async def test_a_file_can_be_opened_for_a_known_person_once(client, charity, staff, household):
    child = await Beneficiary.objects.acreate(charity=charity, household=household, first_name="Adam")
    body = payload(household, beneficiary_id=str(child.id))
    body.pop("child")
    made = await send(client, "POST", charity, staff, "", body)
    assert made.status_code == 201 and made.json()["child_id"] == str(child.id)
    again = await send(client, "POST", charity, staff, "", body)
    assert (again.status_code, again.json()["detail"]) == (409, "error.orphans.already_has_file")


async def test_a_repeated_request_answers_the_first_file(client, charity, staff, household):
    body = payload(household, client_uuid=str(uuid.uuid4()))
    first = await send(client, "POST", charity, staff, "", body)
    second = await send(client, "POST", charity, staff, "", body)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"]
    assert await OrphanFile.objects.filter(charity=charity).acount() == 1


async def test_references_of_another_organization_are_refused(
    client, charity, other_charity, staff, household, make_user
):
    made = await make_file(client, charity, staff, household)
    foreign_home = await sync_to_async(new_household)(other_charity)
    foreign_child = await Beneficiary.objects.acreate(charity=other_charity, first_name="Foreign")
    foreign_worker = await astaff(other_charity, make_user, "foreign@example.org", PROGRAM)
    child_only = payload(household, beneficiary_id=str(foreign_child.id))
    child_only.pop("child")
    calls = [
        ("POST", "", payload(foreign_home)),
        ("POST", "", child_only),
        ("PATCH", f"/{made['id']}", {"responsible_worker_id": str(foreign_worker.id)}),
        ("POST", "/duplicate-check", {"beneficiary_id": str(foreign_child.id)}),
    ]
    for method, path, body in calls:
        answer = await send(client, method, charity, staff, path, body)
        assert (answer.status_code, answer.json()["detail"]) == (400, REFERENCE), (method, path)


async def test_editing_the_child_moves_the_dates_worked_out_from_it(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}"
    changed = await send(client, "PATCH", charity, staff, path, {"child": {"date_of_birth": "2015-03-14"}})
    assert (changed.json()["birth_date"], changed.json()["first_name"]) == ("2015-03-14", "Sara")
    assert changed.json()["planned_exit_date"] == "2033-06-30"
    assert (await send(client, "PATCH", charity, staff, path, {"child": {"first_name": None}})).status_code == 422
    # Null puts a choice back to its default instead of emptying it.
    reset = await send(client, "PATCH", charity, staff, path, {"father_status": None, "languages": None})
    assert (reset.json()["father_status"], reset.json()["languages"]) == ("unknown", [])
    assert reset.json()["orphan_class"] == "none"


async def test_a_change_of_care_is_kept_with_its_reason(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    body = {"lives_with": "grandparent", "caregiver_name": "Ruth Example", "care_change_reason": "Mother moved"}
    assert (await send(client, "PATCH", charity, staff, f"/{made['id']}", body)).status_code == 200
    kept = [row async for row in OrphanCareChange.objects.filter(orphan_id=made["id"]).order_by("id")]
    assert (kept[-1].before["lives_with"], kept[-1].after["lives_with"]) == ("mother", "grandparent")
    assert kept[-1].reason == "Mother moved"
    books = (await send(client, "GET", charity, staff, f"/{made['id']}/history")).json()
    assert books["care"][0]["after"]["caregiver_name"] == "Ruth Example"


async def test_the_books_name_only_people_of_this_organization(
    client, charity, other_charity, staff, household, make_user
):
    member = await astaff(charity, make_user, "named@example.org", PROGRAM)
    outsider = await astaff(other_charity, make_user, "unnamed@example.org", PROGRAM)
    for person, first in ((member, "Known"), (outsider, "Foreign")):
        await type(person).objects.filter(pk=person.pk).aupdate(first_name=first, last_name="Worker")
    made = await make_file(client, charity, staff, household)
    change = {"field": "responsible_worker", "before": str(member.id), "after": str(outsider.id)}
    await OrphanChange.objects.acreate(orphan_id=made["id"], action="updated", fields=[change])
    books = (await send(client, "GET", charity, staff, f"/{made['id']}/history")).json()
    field = next(row for row in books["changes"] if row["action"] == "updated")["fields"][0]
    assert (field["before_name"], field["after_name"]) == ("Known Worker", None)
    assert "Foreign" not in json.dumps(books)


async def test_the_accepted_classes_decide_by_any_group_of_the_child(client, charity, staff, household):
    chosen = {"accepted_classes": ["maternal"], "file_prefix": "zz"}
    assert (await send(client, "PUT", charity, staff, "/settings", chosen)).json()["file_prefix"] == "ZZ"
    both = await make_file(client, charity, staff, household, father_status="missing", mother_status="deceased")
    assert both["file_number"] == "ZZ-000001"
    assert (both["orphan_class"], both["classes"]) == ("father_missing", ["maternal", "father_missing"])
    assert both["class_accepted"] is True
    outside = await make_file(client, charity, staff, household, child=BROTHER)
    assert outside["class_accepted"] is False
    for group, expected in (("maternal", [both["id"]]), ("double", [])):
        found = await send(client, "GET", charity, staff, "", params={"orphan_class": group})
        assert [row["id"] for row in found.json()["items"]] == expected
    for impossible in ({"school_year_end_month": 2, "school_year_end_day": 31}, {"score_weights": {"housing": 101}}):
        answer = await send(client, "PUT", charity, staff, "/settings", impossible)
        assert answer.status_code in (400, 422), impossible


# ── identity and health ──


async def test_identity_and_health_open_with_their_permission_and_are_logged(
    client, charity, staff, household, make_user
):
    made = await make_file(
        client, charity, staff, household,
        identity={"id_number": "test 0001", "nationality": "Exampleland"}, health={"general_health": "good"},
    )  # fmt: skip
    file = f"/{made['id']}"
    opened = await send(client, "POST", charity, staff, f"{file}/identity")
    assert (opened.status_code, opened.json()["id_number"]) == (200, "TEST0001")
    health = await send(client, "POST", charity, staff, f"{file}/health")
    assert (health.status_code, health.json()["general_health"]) == (200, "good")
    logged = [row.action async for row in OrphanAccessLog.objects.filter(orphan_ref=made["id"]).order_by("id")]
    assert [action for action in logged if action != "view"] == ["identity", "health"]
    team = await astaff(charity, make_user, "team@example.org", PROGRAM, "orphans.edit")
    for method, path, body in (
        ("POST", f"{file}/identity", None),
        ("POST", f"{file}/health", None),
        ("PATCH", file, {"identity": {"nationality": "Other"}}),
        ("PATCH", file, {"health": {"general_health": "poor"}}),
    ):
        assert (await send(client, method, charity, team, path, body)).status_code == 403, (method, path)
    # What they read of the file, its books and the list never has the sealed values.
    for path in (file, f"{file}/history", ""):
        text = (await send(client, "GET", charity, team, path)).text
        assert "TEST0001" not in text and "Exampleland" not in text, path


# ── the duplicate guard ──


async def test_the_same_id_number_or_a_similar_child_asks_first(client, charity, staff, household):
    first = await make_file(client, charity, staff, household, identity={"id_number": "TEST-0001"})
    again = payload(household, child=BROTHER, identity={"id_number": "test 0001"})
    refused = await send(client, "POST", charity, staff, "", again)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.orphans.possible_duplicate")
    similar = {"household_id": str(household.id), "first_name": "Sara", "last_name": "Example",
               "date_of_birth": "2016-03-14"}  # fmt: skip
    check = (await send(client, "POST", charity, staff, "/duplicate-check", similar)).json()["candidates"]
    assert [row["by"] for row in check] == [["household_birth_name"]]
    assert first["file_number"] in json.dumps(check)
    confirmed = await send(client, "POST", charity, staff, "", {**again, "duplicates_confirmed": True})
    assert confirmed.status_code == 201


async def test_a_person_of_the_register_with_the_same_number_counts_however_it_was_typed(
    client, charity, staff, household
):
    await Beneficiary.objects.acreate(
        charity=charity, household=household, first_name="Adam", national_id_number="TEST-00-01"
    )
    refused = await send(client, "POST", charity, staff, "", payload(household, identity={"id_number": "TEST 0001"}))
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.orphans.possible_duplicate")


async def test_without_the_identity_permission_a_number_tells_nothing(client, charity, staff, household, make_user):
    await make_file(client, charity, staff, household, identity={"id_number": "TEST-0001"})
    editor = await astaff(charity, make_user, "editor@example.org", PROGRAM, "orphans.edit")
    other = await sync_to_async(new_household)(charity, "H-2026-0002", "Other Example")
    answers = []
    for number in ("TEST-0001", "TEST-0009"):
        check = await send(client, "POST", charity, editor, "/duplicate-check", {"id_number": number})
        body = {"household_id": str(other.id), "child": BROTHER, "identity": {"id_number": number}}
        made = await send(client, "POST", charity, editor, "", body)
        answers.append((check.json(), made.status_code, made.json()["detail"]))
    assert answers == [({"candidates": []}, 403, "error.orphans.identity_forbidden")] * 2
    # Whoever may search by number leaves a trace in the access log.
    hit = await send(client, "POST", charity, staff, "/duplicate-check", {"id_number": "TEST-0001"})
    assert len(hit.json()["candidates"]) == 1
    assert await OrphanAccessLog.objects.filter(charity=charity, action="id_lookup").acount() == 1


# ── the list and its export ──


async def test_the_list_filters_and_finds_by_number_and_name(client, charity, staff, household):
    sara = await make_file(client, charity, staff, household, source_partner="Example Partner")
    adam = await make_file(client, charity, staff, household, child=BROTHER)
    await OrphanFile.objects.filter(id=adam["id"]).aupdate(status="active")

    async def found(**params):
        listed = await send(client, "GET", charity, staff, "", params=params)
        assert listed.status_code == 200, listed.text
        assert listed.json()["total"] == len(listed.json()["items"])
        return [row["id"] for row in listed.json()["items"]]

    assert set(await found()) == {sara["id"], adam["id"]}
    assert await found(q="CF-000002") == await found(q="Adam") == await found(status="active") == [adam["id"]]
    assert await found(gender="female") == await found(source_partner="example partner") == [sara["id"]]
    assert await found(worker="me") == []
    assert (await send(client, "GET", charity, staff, "", params={"worker": "somebody"})).status_code == 400


async def test_a_child_with_only_a_birth_year_has_an_estimated_age(client, charity, staff, household):
    year = date.today().year - 9
    child = await Beneficiary.objects.acreate(charity=charity, household=household, first_name="Lina", code="B-1")
    round_ = await AssessmentRound.objects.acreate(charity=charity, name="Visits", code_prefix="HHA")
    visit = await HouseholdAssessment.objects.acreate(
        charity=charity, household=household, round=round_, code="HHA-1", number=1
    )
    await AssessmentMember.objects.acreate(assessment=visit, beneficiary=child, given_name="Lina", birth_year=year)
    body = payload(household, beneficiary_id=str(child.id))
    body.pop("child")
    made = (await send(client, "POST", charity, staff, "", body)).json()
    await make_file(client, charity, staff, household, child=BROTHER)

    async def found(**params):
        rows = (await send(client, "GET", charity, staff, "", params=params)).json()["items"]
        return {row["first_name"]: (row["age"], row["age_estimated"]) for row in rows}

    everyone = await found()
    assert everyone["Lina"] == (9, True) and everyone["Adam"][1] is False
    assert set(await found(age_min=9, age_max=9)) == {"Lina"}
    assert "Lina" not in await found(age_min=10)
    detail = (await send(client, "GET", charity, staff, f"/{made['id']}")).json()
    assert (detail["age"], detail["age_estimated"], detail["age_in_intake_range"]) == (9, True, None)
    await OrphanFile.objects.filter(id=made["id"]).aupdate(status="active", waiting_since=date.today())
    waiting = await sync_to_async(waiting_list)(charity)
    assert [(row["age"], row["age_estimated"]) for row in waiting] == [(9, True)]


async def test_the_export_leaves_identity_out_unless_asked_for_with_a_reason(
    client, charity, staff, household, make_user
):
    await make_file(client, charity, staff, household, identity={"id_number": "TEST-0001"})

    async def cells(user, **params):
        answer = await send(client, "GET", charity, user, "/export.xlsx", params=params)
        assert answer.status_code == 200, answer.text
        sheet = load_workbook(io.BytesIO(answer.content)).active
        return {str(cell.value) for row in sheet.iter_rows() for cell in row}

    plain = await cells(staff)
    assert {"CF-000001", "Sara"} <= plain and "TEST0001" not in plain
    assert "TEST0001" in await cells(staff, include_identity=True, reason="Yearly check")
    rows = OrphanAccessLog.objects.filter(charity=charity, action__startswith="export").order_by("id")
    # A plain export is one row; one with identity is a row per child, with the reason.
    assert [(row.action, row.detail) async for row in rows] == [
        ("export", "rows=1"),
        ("export_identity", "Yearly check"),
    ]
    exporter = await astaff(charity, make_user, "exporter@example.org", PROGRAM, "orphans.export")
    refused = await send(client, "GET", charity, exporter, "/export.xlsx", params={"include_identity": True})
    assert refused.status_code == 403


async def test_a_file_and_its_household_go_only_the_right_way(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    await OrphanFile.objects.filter(pk=made["id"]).aupdate(status="suspended")
    kept = await send(client, "DELETE", charity, staff, f"/{made['id']}")
    assert (kept.status_code, kept.json()["detail"]) == (409, "error.orphans.not_deletable")
    await OrphanFile.objects.filter(pk=made["id"]).aupdate(status="candidate")
    assert (await send(client, "DELETE", charity, staff, f"/{made['id']}")).status_code == 204
    assert await BeneficiaryHousehold.objects.filter(id=household.id).aexists()
    assert await Beneficiary.objects.filter(id=made["child_id"]).aexists()  # still a person of the register


async def test_undoing_the_childs_record_from_the_history(client, charity, staff, household, owner_user, make_user):
    """Refused while the file exists; for someone who may not see the child the entry does not exist."""
    from apps.history.models import ChangeLog
    from tests.people import unlock_orphans

    made = await make_file(client, charity, staff, household)
    entry = await ChangeLog.objects.filter(object_id=str(made["child_id"]), action="create").afirst()
    path = f"/api/v1/charities/{charity.id}/history/{{}}/revert"
    undoer = await astaff(
        charity, make_user, "undoer@example.org", "history.revert", "history.view_all", unlocked=False
    )
    answers = [
        await client.post(path.format(pk), json={"force": True}, headers=auth_headers(undoer))
        for pk in (entry.id, uuid.uuid4())
    ]
    assert answers[0].status_code == 404 and answers[0].text == answers[1].text
    await sync_to_async(unlock_orphans)(owner_user, charity)
    told = await client.post(path.format(entry.id), json={"force": True}, headers=auth_headers(owner_user))
    assert (told.status_code, told.json()["detail"]) == (409, "error.orphans.child_has_file")


async def test_intake_age_is_the_age_on_the_day_of_intake(client, charity, staff, household):
    today = date.today()
    born = date(today.year - 16, 1, 1) - timedelta(days=1)
    child = {"first_name": "Noah", "date_of_birth": born.isoformat()}
    intake = date(born.year + 13, 1, 1).isoformat()
    made = await make_file(client, charity, staff, household, child=child, intake_date=intake)
    assert made["age"] >= 16 and made["age_in_intake_range"] is True
