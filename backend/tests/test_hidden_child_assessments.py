"""A child with a child file on household assessments. Someone the child is hidden from never learns of it: not from a
roster, the needs map, a review mark, an import count or an error. Whoever sees the child gets the match."""

import json
import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async

from apps.assessments.models import AssessmentMember, HouseholdAssessment
from apps.beneficiaries.models import Beneficiary
from apps.history.models import ChangeLog
from apps.orphans.models import OrphanFile
from tests.assessment_forms import (
    ADAM,
    MARY,
    SARA,
    commit,
    form,
    make_round,
    next_version,
    read,
    save,
    saved,
    sheet,
    upload,
    url,
)
from tests.child_files import modules_on, new_household, staff_with
from tests.conftest import auth_headers
from tests.people import switch_modules

pytestmark = pytest.mark.django_db(transaction=True)

ASSESSOR = (
    "assessments.view", "assessments.collect", "assessments.manage", "assessments.view_sensitive",
    "assessments.view_identity", "assessments.view_health", "assessments.view_protection", "beneficiaries.view",
)  # fmt: skip


@pytest.fixture
def worker(charity, make_user):
    """Sees every group of an assessment, nothing of the child files."""
    return staff_with(charity, make_user, "worker@example.org", *ASSESSOR, unlocked=False)


@pytest.fixture
def locked(charity, make_user):
    return staff_with(charity, make_user, "locked@example.org", *ASSESSOR, "orphans.program", unlocked=False)


@pytest.fixture
def seer(charity, make_user):
    return staff_with(charity, make_user, "seer@example.org", *ASSESSOR, "orphans.program")


@pytest.fixture
def household(charity):
    modules_on(charity)
    return new_household(charity, phone="+90 555 000 00 01")


@pytest.fixture
def child(charity, household):
    """Sara Example, born 2015: the only person of the household in the register, and hidden."""
    sara = Beneficiary.objects.create(
        charity=charity, household=household, code="B-1", first_name="Sara", last_name="Example",
        date_of_birth=date(2015, 5, 5),
    )  # fmt: skip
    OrphanFile.objects.create(charity=charity, child=sara, household=household, file_number="CF-000001")
    return sara


async def _linked(client, charity, seer, household, round_id) -> dict:
    """An assessment saved by someone who sees the child: her row is linked to the child."""
    made = await saved(client, charity, seer, form(round_id, household_id=household.id, members=[MARY, SARA]))
    assert [m["match_status"] for m in made["members"]] == ["created", "linked"]
    return made


# What the person holding the pen wrote, and the row's own id and place.
PERSONAL = {
    "id", "position", "given_name", "family_name", "birth_year", "gender", "relation", "school_work", "needs",
    "vocational_field",
}  # fmt: skip


def _named(value) -> str:
    return json.dumps(value, default=str)


async def test_saving_a_roster_treats_the_child_as_an_unknown_person(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, worker)
    exact = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[SARA, ADAM]))
    # Sara fits the hidden child, Adam fits nobody: the same answer for both.
    assert [m["match_status"] for m in exact["members"]] == [None, None]
    assert exact["review_count"] == 0 and str(child.id) not in _named(exact)
    assert exact["members"][0]["candidate_ids"] == exact["members"][1]["candidate_ids"] == []
    # The person who sees the child finds the row waiting, with the child as the candidate.
    seen = await read(client, charity, seer, f"/assessments/{exact['id']}")
    assert seen["review_count"] == 1
    assert [c["id"] for c in seen["members"][0]["candidates"]] == [str(child.id)]


async def test_no_row_tells_which_one_is_the_child(client, charity, household, child, worker, locked, seer):
    """One roster with every kind of row there is: a made person, the hidden child, a person who left the register, and
    a row whose only candidate is the child. Without the child file all of them read alike."""
    r = await make_round(client, charity, seer)
    similar = {**SARA, "birth_year": 2016, "family_name": "Exampel"}
    made = await saved(client, charity, seer, form(r["id"], household_id=household.id, members=[MARY, SARA, ADAM]))
    waiting = await saved(client, charity, seer, form(r["id"], household_id=household.id, members=[similar]))
    assert [m["match_status"] for m in made["members"]] == ["created", "linked", "created"]
    assert waiting["members"][0]["match_status"] == "review"
    await Beneficiary.objects.filter(id=made["members"][2]["beneficiary_id"]).adelete()
    for user in (worker, locked):
        rows = []
        for one in (made, waiting):
            seen = await read(client, charity, user, f"/assessments/{one['id']}")
            assert (seen["links_hidden"], seen["review_count"]) == (True, 0)
            assert str(child.id) not in _named(seen)
            rows += [{k: v for k, v in m.items() if k not in PERSONAL} for m in seen["members"]]
        assert len(rows) == 4 and all(row == rows[0] for row in rows)
        assert (rows[0]["beneficiary_id"], rows[0]["match_status"]) == (None, None)
        assert rows[0]["candidate_ids"] == rows[0]["candidates"] == []
        listed = await read(client, charity, user, "/assessments", latest_only="false")
        assert [a["review_count"] for a in listed["results"]] == [0, 0]
        # Deciding on any of them is the same refusal.
        answers = set()
        for one in (made, waiting):
            await HouseholdAssessment.objects.filter(household=household).aupdate(is_latest=False)
            await HouseholdAssessment.objects.filter(id=one["id"]).aupdate(is_latest=True)
            for row in one["members"]:
                path = url(charity, f"/assessments/{one['id']}/members/{row['id']}/resolve")
                refused = await client.post(path, json={"action": "create"}, headers=auth_headers(user))
                answers.add((refused.status_code, refused.text))
        assert answers == {(409, '{"detail":"error.assessments.member_not_in_review"}')}
    seen = await read(client, charity, seer, f"/assessments/{made['id']}")
    assert [m["match_status"] for m in seen["members"]] == ["created", "linked", "review"]
    assert (seen["members"][1]["beneficiary_id"], seen["links_hidden"]) == (str(child.id), False)


async def test_an_organization_without_child_files_keeps_its_links(client, charity, worker):
    await sync_to_async(modules_on)(charity)
    r = await make_round(client, charity, worker)
    made = await saved(client, charity, worker, form(r["id"], members=[MARY]))
    assert (made["links_hidden"], made["members"][0]["match_status"]) == (True, None)
    await sync_to_async(switch_modules)(charity, orphans=False)
    seen = await read(client, charity, worker, f"/assessments/{made['id']}")
    assert (seen["links_hidden"], seen["members"][0]["match_status"]) == (False, "created")
    assert seen["members"][0]["beneficiary_id"]


async def test_a_worker_s_new_version_keeps_what_waits_for_the_childs_team(
    client, charity, household, child, worker, seer
):
    r = await make_round(client, charity, seer)
    first = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[SARA]))
    second = await saved(client, charity, worker, next_version(first, r["id"], members=[SARA]))
    assert (second["members"][0]["match_status"], second["review_count"]) == (None, 0)
    seen = await read(client, charity, seer, f"/assessments/{second['id']}")
    assert seen["review_count"] == 1 and str(child.id) in seen["members"][0]["candidate_ids"]


async def test_the_history_does_not_show_which_row_was_decided(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, seer)
    made = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[MARY, SARA]))
    row = made["members"][1]["id"]
    path = url(charity, f"/assessments/{made['id']}/members/{row}/resolve")
    body = {"action": "link", "beneficiary_id": str(child.id)}
    assert (await client.post(path, json=body, headers=auth_headers(seer))).status_code == 200
    assert await ChangeLog.objects.filter(object_id=row, action="update").aexists()
    query = {"root_model": "beneficiaries.BeneficiaryHousehold", "root_id": str(household.id)}
    listed = await read(client, charity, worker, "/history", **query)
    assert listed["results"] and row not in _named(listed)
    # Also after the only file is gone.
    await OrphanFile.objects.filter(child=child).adelete()
    assert row not in _named(await read(client, charity, worker, "/history", **query))


async def test_a_file_opened_by_mistake_leaves_no_mark_on_the_row(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, seer)
    made = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[SARA]))
    await OrphanFile.objects.filter(child=child).adelete()
    seen = await read(client, charity, worker, f"/assessments/{made['id']}")
    assert (seen["members"][0]["match_status"], seen["members"][0]["candidate_ids"]) == (None, [])


async def test_the_needs_map_names_no_child_and_its_counts_agree(
    client, charity, household, child, worker, locked, seer
):
    r = await make_round(client, charity, seer)
    await _linked(client, charity, seer, household, r["id"])
    summaries = [await read(client, charity, user, "/assessments/needs") for user in (worker, locked, seer)]
    assert summaries[0] == summaries[1] == summaries[2]  # the roster's own numbers, the same for everyone
    counted = {f["key"]: f for f in summaries[0]["filters"]}["children_support"]
    assert counted["count"] == counted["people"] == 1
    assert str(child.id) not in _named(summaries)
    for user in (worker, locked):
        listed = await read(client, charity, user, "/assessments/needs/children_support")
        assert listed["people"] == counted["count"] and str(child.id) not in _named(listed)
        person = listed["results"][0]["people"][0]
        assert (person["beneficiary_id"], person["match_status"], listed["links_hidden"]) == (None, None, True)
    listed = await read(client, charity, seer, "/assessments/needs/children_support")
    person = listed["results"][0]["people"][0]
    assert (person["beneficiary_id"], person["match_status"]) == (str(child.id), "linked")


async def test_lists_count_waiting_rows_as_the_detail_shows_them(client, charity, household, child, worker, seer):
    """`needs_review` and `review_count` never differ between the list and the assessment."""
    r = await make_round(client, charity, worker)
    made = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[SARA]))
    for user, waiting in ((worker, 0), (seer, 1)):
        listed = await read(client, charity, user, "/assessments")
        filtered = await read(client, charity, user, "/assessments", needs_review="true")
        detail = await read(client, charity, user, f"/assessments/{made['id']}")
        assert listed["results"][0]["review_count"] == detail["review_count"] == filtered["count"] == waiting


async def test_an_import_row_like_the_child_is_not_counted_as_review(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, worker)
    rows = [
        ["A-1", "Mary Example", "+90 555 000 00 01", "North", "Riverside", "yes", "", "Sara Example", "2016", "", ""],
        ["A-1", "", "", "", "", "", "", "Adam Example", "2018", "", ""],
    ]
    content = sheet(rows)
    dry_seer = await commit(client, charity, seer, content, r["id"], dry_run=True)
    assert dry_seer["summary"]["review"] == 1  # the check itself: who sees the child is asked about the row
    preview = await upload(client, charity, worker, "/assessments/import/preview", content, round_id=r["id"])
    assert preview.status_code == 200 and str(child.id) not in preview.text
    for dry_run in (True, False):
        done = await commit(client, charity, worker, content, r["id"], dry_run=dry_run)
        assert (done["summary"]["created"], done["summary"]["review"]) == (1, 0), dry_run
        assert str(child.id) not in _named(done)
    rows = AssessmentMember.objects.filter(assessment__charity=charity)
    assert {row.match_status async for row in rows} == {"created"}


async def test_naming_the_child_on_a_roster_is_the_unknown_ids_error(client, charity, household, child, worker, locked):
    r = await make_round(client, charity, worker)
    for user in (worker, locked):
        answers = []
        for person_id in (child.id, uuid.uuid4()):
            body = form(r["id"], household_id=household.id, members=[{**SARA, "beneficiary_id": str(person_id)}])
            refused = await save(client, charity, user, body)
            synced = await client.post(
                url(charity, "/assessments/sync"),
                json={"items": [{**body, "client_uuid": "6f1c2a8e-3b7d-4c55-9e0a-1d2b3c4d5e6f"}]},
                headers=auth_headers(user),
            )
            answers.append((refused.status_code, refused.text, synced.json()))
        assert answers[0] == answers[1]
        assert answers[0][0] == 400 and "error.assessments.member_not_in_household" in answers[0][1]
    assert not await HouseholdAssessment.objects.filter(charity=charity).aexists()


async def test_resolving_a_row_to_the_child_is_the_unknown_ids_error(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, worker)
    adult = {"given_name": "Mary", "family_name": "Example", "birth_year": 1988}
    first = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[adult]))
    similar = [{"given_name": "Mary", "family_name": "Example", "birth_year": 1989}]
    second = await saved(client, charity, worker, next_version(first, r["id"], members=similar))
    row = second["members"][0]
    assert row["match_status"] == "review"
    path = url(charity, f"/assessments/{second['id']}/members/{row['id']}/resolve")

    async def link(user, person_id):
        body = {"action": "link", "beneficiary_id": str(person_id)}
        answer = await client.post(path, json=body, headers=auth_headers(user))
        return answer.status_code, answer.text

    hidden, unknown = await link(worker, child.id), await link(worker, uuid.uuid4())
    assert hidden == unknown and hidden[0] == 400
    assert (await link(seer, child.id))[0] == 200


async def test_who_sees_the_child_links_the_row_saved_without_her(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, worker)
    made = await saved(client, charity, worker, form(r["id"], household_id=household.id, members=[SARA]))
    row = made["members"][0]
    path = url(charity, f"/assessments/{made['id']}/members/{row['id']}/resolve")
    body = {"action": "link", "beneficiary_id": str(child.id)}
    # For the worker the row is settled: the same 409 as for any row that is not under review.
    settled = await client.post(path, json=body, headers=auth_headers(worker))
    assert (settled.status_code, settled.json()["detail"]) == (409, "error.assessments.member_not_in_review")
    linked = await client.post(path, json=body, headers=auth_headers(seer))
    assert linked.status_code == 200 and linked.json()["beneficiary_id"] == str(child.id)
    assert (await read(client, charity, seer, f"/assessments/{made['id']}"))["review_count"] == 0


async def test_the_exports_name_no_hidden_child(client, charity, household, child, worker, seer):
    r = await make_round(client, charity, seer)
    await _linked(client, charity, seer, household, r["id"])
    answer = await client.get(
        url(charity, "/assessments/export"), params={"format": "csv"}, headers=auth_headers(worker)
    )
    assert answer.status_code == 200
    assert str(child.id) not in answer.text and child.code not in answer.text


async def test_deleting_a_version_a_child_visit_uses_names_the_visit_only_to_the_programme(
    client, charity, household, child, worker, seer
):
    from apps.orphans.models import OrphanVisit

    r = await make_round(client, charity, seer)
    made = await saved(client, charity, seer, form(r["id"], household_id=household.id, members=[]))
    orphan = await OrphanFile.objects.aget(child=child)
    await OrphanVisit.objects.acreate(
        charity=charity, orphan=orphan, kind="reassessment", outcome="done", visit_date=date(2026, 11, 20),
        assessment_id=made["id"],
    )  # fmt: skip
    path = url(charity, f"/assessments/{made['id']}")
    neutral = await client.delete(path, headers=auth_headers(worker))
    assert (neutral.status_code, neutral.json()["detail"]) == (409, "error.assessments.version_in_use")
    told = await client.delete(path, headers=auth_headers(seer))
    assert (told.status_code, told.json()["detail"]) == (409, "error.orphans.assessment_has_visit")
