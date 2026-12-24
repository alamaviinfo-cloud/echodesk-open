"""The sealed protection track: only `orphans.protection` knows it exists. Everyone else gets the same 403 with and
without a record, and no score, task, delete, rollback or notice tells them there is one."""

import uuid
from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async

from apps.assessments.models import AssessmentRound, HouseholdAssessment
from apps.autonotify.models import AutoNotifySend
from apps.beneficiaries.models import BeneficiaryHousehold
from apps.mailer.models import OutboundEmail
from apps.orphans.models import OrphanAccessLog, OrphanChange, OrphanFile, OrphanTask, ProtectionConcern
from tests.child_files import (
    PROGRAM,
    TEAM,
    WELLBEING,
    YESTERDAY,
    accepted_file,
    astaff,
    make_file,
    modules_on,
    new_household,
    send,
    staff_with,
)
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

OFFICER = "orphans.protection"


@pytest.fixture
def staff(charity, make_user):
    """Every programme permission but the protection track."""
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM, "orphans.decide", "beneficiaries.delete")


@pytest.fixture
def officer(charity, make_user):
    return staff_with(charity, make_user, "officer@example.org", OFFICER)


@pytest.fixture
def household(charity):
    return new_household(charity)


async def _concern(client, charity, officer, household, orphan_id=None) -> dict:
    body = {"household_id": str(household.id), "concern_type": "neglect", "risk_level": "high", "observed": "Sealed"}
    if orphan_id:
        body["orphan_id"] = orphan_id
    response = await send(client, "POST", charity, officer, "/protection", body)
    assert response.status_code == 201, response.text
    return response.json()


def _flagged_assessment(charity, household):
    round_ = AssessmentRound.objects.create(charity=charity, name="Visits", code_prefix="HHA")
    return HouseholdAssessment.objects.create(
        charity=charity, household=household, round=round_, code="HHA-001", number=1,
        visit_date=date.today() - timedelta(days=2), protection_concern=True,
    )  # fmt: skip


async def test_without_the_permission_the_answer_is_the_same_with_and_without_a_record(
    client, charity, staff, officer, household
):
    async def answers(concern_id) -> set:
        body = {"household_id": str(household.id), "concern_type": "neglect", "risk_level": "high"}
        calls = [
            ("GET", "/protection", None),
            ("POST", "/protection", body),
            ("GET", "/protection/access-log", None),
            ("GET", f"/protection/{concern_id}", None),
            ("PATCH", f"/protection/{concern_id}", {"risk_level": "low"}),
            ("POST", f"/protection/{concern_id}/follow-ups", {"happened_on": YESTERDAY}),
            ("POST", f"/protection/{concern_id}/close", {}),
            ("POST", f"/protection/{concern_id}/reopen", None),
        ]
        found = [await send(client, method, charity, staff, path, data) for method, path, data in calls]
        return {(answer.status_code, answer.text) for answer in found}

    before = await answers(uuid.uuid4())
    made = await make_file(client, charity, staff, household)
    concern = await _concern(client, charity, officer, household, made["id"])
    after = await answers(concern["id"])
    assert before == after == {(403, '{"detail":"error.auth.permission_denied"}')}


async def test_no_screen_of_the_programme_shows_a_trace(client, charity, staff, officer, household):
    made = await make_file(client, charity, staff, household)
    paths = ("", f"/{made['id']}", f"/{made['id']}/history", f"/{made['id']}/tasks", f"/{made['id']}/score",
             "/open-items", "/supervision", "/tasks", "/waiting-list")  # fmt: skip

    async def screens() -> dict:
        return {path: (await send(client, "GET", charity, staff, path)).json() for path in paths}

    before = await screens()
    concern = await _concern(client, charity, officer, household, made["id"])
    follow_up = {"happened_on": YESTERDAY, "note": "Sealed"}
    added = await send(client, "POST", charity, officer, f"/protection/{concern['id']}/follow-ups", follow_up)
    assert added.status_code == 201, added.text
    assert await screens() == before
    log = await send(client, "GET", charity, staff, "/access-log")
    assert "protect" not in log.text and "Sealed" not in log.text
    assert not await OrphanChange.objects.filter(orphan_id=made["id"], action__icontains="protect").aexists()
    assert not await OrphanAccessLog.objects.filter(charity=charity, action__icontains="protect").aexists()


async def test_the_officer_works_the_record_and_closing_asks_about_the_report(
    client, charity, officer, staff, household
):
    concern = await _concern(client, charity, officer, household)
    path = f"/protection/{concern['id']}"
    for body, code in (
        ({}, "error.orphans.ministry_report_required"),
        ({"reported_to_ministry": False}, "error.orphans.ministry_reason_required"),
        ({"reported_to_ministry": True, "ministry_report_reason": "High risk"}, "error.orphans.reported_on_required"),
    ):
        refused = await send(client, "POST", charity, officer, f"{path}/close", body)
        assert (refused.status_code, refused.json()["detail"]) == (400, code)
    done = {"reported_to_ministry": False, "ministry_report_reason": "The risk is gone"}
    closed = await send(client, "POST", charity, officer, f"{path}/close", done)
    assert (closed.status_code, closed.json()["status"]) == (200, "closed")
    assert (await send(client, "POST", charity, officer, f"{path}/close", done)).status_code == 409
    assert (await send(client, "POST", charity, officer, f"{path}/reopen")).json()["status"] == "open"
    log = await send(client, "GET", charity, officer, "/protection/access-log")
    assert {row["action"] for row in log.json()} >= {"create", "close", "reopen"} and "Sealed" not in log.text


async def test_an_officer_without_the_programme_reads_no_child_file(client, charity, staff, officer, household):
    made = await make_file(client, charity, staff, household)
    for path in ("", f"/{made['id']}", "/tasks"):
        assert (await send(client, "GET", charity, officer, path)).status_code == 403, path


async def test_a_record_names_only_files_of_its_own_household(
    client, charity, other_charity, staff, officer, household
):
    elsewhere = await sync_to_async(new_household)(charity, "H-2026-0002", "Other Example")
    foreign = await sync_to_async(new_household)(other_charity, "H-2026-0003", "Foreign Example")
    other = await make_file(client, charity, staff, elsewhere)
    body = {"household_id": str(household.id), "concern_type": "neglect", "risk_level": "low"}
    for extra in ({"orphan_id": other["id"]}, {"household_id": str(foreign.id)}):
        refused = await send(client, "POST", charity, officer, "/protection", {**body, **extra})
        assert refused.status_code == 404, extra


async def test_an_assessment_flag_opens_a_draft_and_tells_only_the_officers(
    client, charity, staff, officer, owner_user, household
):
    made = await make_file(client, charity, staff, household)
    await sync_to_async(_flagged_assessment)(charity, household)
    draft = await ProtectionConcern.objects.aget(household=household)
    assert (draft.status, draft.source) == ("draft", "assessment")
    told = {row.recipient_ref async for row in AutoNotifySend.objects.filter(rule_key="orphans.protection_new")}
    assert told == {f"user:{officer.id}", f"user:{owner_user.id}"}
    mails = [
        mail
        async for mail in OutboundEmail.objects.filter(
            autonotify_sends__rule_key__startswith="orphans.protection"
        ).distinct()
    ]
    for mail in mails:
        for secret in (made["file_number"], household.code, "Sara", "neglect"):
            assert secret not in mail.subject and secret not in mail.body_text


async def test_the_wellbeing_protection_score_is_for_officers_only(client, charity, staff, household, make_user):
    both = await astaff(charity, make_user, "both@example.org", PROGRAM, OFFICER)
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/wellbeing"
    urgent = await send(client, "POST", charity, staff, path, {**WELLBEING, "protection": 1})
    calm = await send(client, "POST", charity, staff, path, WELLBEING)
    # The person who typed the 1 is answered as if it were any other value: no area, no task.
    own = ("id", "created_at")
    shapes = [{key: value for key, value in answer.json().items() if key not in own} for answer in (urgent, calm)]
    assert urgent.status_code == 201 and shapes[0] == shapes[1]
    assert urgent.json()["protection"] is None and urgent.json()["urgent_areas"] == []
    assert not await OrphanTask.objects.filter(orphan_id=made["id"]).aexists()
    assert (await ProtectionConcern.objects.aget(household=household)).source == "wellbeing"
    rows = (await send(client, "GET", charity, both, path)).json()
    assert {row["protection"] for row in rows} == {1, 3}
    assert next(row for row in rows if row["protection"] == 1)["urgent_areas"] == ["protection"]


async def test_a_decision_on_the_child_tells_the_officers_without_naming_it(
    client, charity, staff, officer, owner_user, household, make_user
):
    decider = await astaff(charity, make_user, "decider@example.org", PROGRAM, "orphans.decide")
    await _concern(client, charity, officer, household)
    await accepted_file(client, charity, staff, decider, household)
    sends = [row async for row in AutoNotifySend.objects.filter(rule_key="orphans.protection_decision")]
    assert {row.recipient_ref for row in sends} == {f"user:{officer.id}", f"user:{owner_user.id}"}
    files = [str(pk) async for pk in OrphanFile.objects.values_list("id", flat=True)]
    assert all(pk not in f"{row.occurrence}{row.record_id}" for row in sends for pk in files)


async def test_deleting_a_household_is_the_same_with_a_record_and_the_officer_keeps_it(
    client, charity, staff, officer, household
):
    empty = await sync_to_async(new_household)(charity, "H-2026-0008", "Other Example")
    concern = await _concern(client, charity, officer, household)
    base = f"/api/v1/charities/{charity.id}/households"
    answers = [await client.delete(f"{base}/{home.id}", headers=auth_headers(staff)) for home in (household, empty)]
    assert [(answer.status_code, answer.text) for answer in answers] == [(204, ""), (204, "")]
    assert not await BeneficiaryHousehold.objects.filter(charity=charity).aexists()
    kept = await send(client, "GET", charity, officer, f"/protection/{concern['id']}")
    assert kept.status_code == 200 and kept.json()["household"] == {"id": None, "code": household.code}


async def test_deleting_a_file_leaves_the_record_with_its_number(client, charity, staff, officer, household):
    made = await make_file(client, charity, staff, household)
    concern = await _concern(client, charity, officer, household, made["id"])
    assert (await send(client, "DELETE", charity, staff, f"/{made['id']}")).status_code == 204
    kept = (await send(client, "GET", charity, officer, f"/protection/{concern['id']}")).json()
    assert kept["orphan"] == {"id": None, "file_number": made["file_number"]}
