"""Following a child after intake: visits, the wellbeing form, tasks, goals, the supervisor's screen, reminders."""

import uuid
from datetime import date, time, timedelta

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.assessments.models import AssessmentRound, HouseholdAssessment
from apps.autonotify import engine, times
from apps.autonotify.models import AutoNotifySend
from apps.beneficiaries.models import Beneficiary, BeneficiaryFeedback
from apps.mailer.models import OutboundEmail
from apps.orphans import classify
from apps.orphans.models import OrphanAccessLog, OrphanFile, OrphanTask, OrphanVisit
from apps.tenants.models import Membership
from tests.child_files import (
    BROTHER,
    PROGRAM,
    TEAM,
    WELLBEING,
    YESTERDAY,
    astaff,
    make_file,
    modules_on,
    new_household,
    send,
    staff_with,
    submitted_file,
)
from tests.people import role_of, set_permissions

pytestmark = pytest.mark.django_db(transaction=True)

VISIT = {"kind": "presence", "outcome": "done", "visit_date": YESTERDAY}


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM)


@pytest.fixture
def decider(charity, make_user):
    return staff_with(charity, make_user, "decider@example.org", PROGRAM, "orphans.decide")


@pytest.fixture
def household(charity):
    return new_household(charity)


def _assessment(charity, household, code: str = "HHA-001"):
    round_, _ = AssessmentRound.objects.get_or_create(charity=charity, name="Visits", defaults={"code_prefix": "HHA"})
    return HouseholdAssessment.objects.create(
        charity=charity, household=household, round=round_, code=code, number=1, visit_date=date.today()
    )


async def _tick(charity) -> None:
    """The scheduled notices of this morning."""
    now = await sync_to_async(times.at_local)(charity, date.today(), time(9, 30))
    await sync_to_async(engine.tick)(now=now)


async def _told(rule: str) -> set[str]:
    return {row.recipient_ref async for row in AutoNotifySend.objects.filter(rule_key=f"orphans.{rule}")}


def _ref(user) -> str:
    return f"user:{user.id}"


# ── visits ──


async def test_a_visit_sent_twice_from_a_phone_is_one_visit(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    other = await make_file(client, charity, staff, household, child=BROTHER)
    body = {**VISIT, "client_uuid": str(uuid.uuid4())}
    first = await send(client, "POST", charity, staff, f"/{made['id']}/visits", body)
    again = await send(client, "POST", charity, staff, f"/{made['id']}/visits", body)
    assert (first.status_code, again.status_code) == (201, 200) and first.json() == again.json()
    clash = await send(client, "POST", charity, staff, f"/{other['id']}/visits", body)
    assert (clash.status_code, clash.json()["detail"]) == (409, "error.orphans.client_uuid_conflict")
    assert await OrphanVisit.objects.acount() == 1


async def test_only_a_done_visit_moves_the_next_one(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/visits"
    before = (await OrphanFile.objects.aget(pk=made["id"])).next_visit_date
    tomorrow = (date.today() + timedelta(days=3)).isoformat()
    for body, code in (
        ({**VISIT, "outcome": "not_possible"}, "error.orphans.reason_required"),
        ({**VISIT, "visit_date": tomorrow}, "error.orphans.date_in_future"),
    ):
        refused = await send(client, "POST", charity, staff, path, body)
        assert (refused.status_code, refused.json()["detail"]) == (400, code)
    missed = {**VISIT, "outcome": "not_possible", "not_possible_reason": "security"}
    assert (await send(client, "POST", charity, staff, path, missed)).status_code == 201
    assert (await OrphanFile.objects.aget(pk=made["id"])).next_visit_date == before
    assert (await send(client, "POST", charity, staff, path, VISIT)).status_code == 201
    moved = (await OrphanFile.objects.aget(pk=made["id"])).next_visit_date
    assert moved == classify.add_months(date.fromisoformat(YESTERDAY), 6)


async def test_field_workers_record_only_on_their_own_files(client, charity, staff, household, make_user):
    worker = await astaff(charity, make_user, "field@example.org", PROGRAM, "orphans.edit_assigned")
    theirs = await make_file(client, charity, staff, household, responsible_worker_id=str(worker.id))
    other = await make_file(client, charity, staff, household, child=BROTHER)
    for path, body in (("visits", VISIT), ("wellbeing", WELLBEING)):
        assert (await send(client, "POST", charity, worker, f"/{theirs['id']}/{path}", body)).status_code == 201
        assert (await send(client, "POST", charity, staff, f"/{theirs['id']}/{path}", body)).status_code == 201
        refused = await send(client, "POST", charity, worker, f"/{other['id']}/{path}", body)
        assert (refused.status_code, refused.json()["detail"]) == (403, "error.orphans.edit_forbidden")


async def test_links_stay_inside_the_household_and_the_file(client, charity, other_charity, staff, household):
    made = await make_file(client, charity, staff, household)
    elsewhere = await sync_to_async(new_household)(charity, "H-2026-0002", "Other Example")
    other = await make_file(client, charity, staff, elsewhere)
    foreign = await sync_to_async(new_household)(other_charity)
    visits, wellbeing = f"/{made['id']}/visits", f"/{made['id']}/wellbeing"
    for home, expected in ((elsewhere, 404), (foreign, 404), (household, 201)):
        assessment = await sync_to_async(_assessment)(home.charity, home, f"HHA-{home.code[-3:]}")
        body = {**VISIT, "kind": "reassessment", "assessment_id": str(assessment.id)}
        assert (await send(client, "POST", charity, staff, visits, body)).status_code == expected
    their_visit = (await send(client, "POST", charity, staff, f"/{other['id']}/visits", VISIT)).json()
    own_visit = (await send(client, "POST", charity, staff, visits, VISIT)).json()
    for visit, expected in ((their_visit, 404), (own_visit, 201)):
        answer = await send(client, "POST", charity, staff, wellbeing, {**WELLBEING, "visit_id": visit["id"]})
        assert answer.status_code == expected


# ── wellbeing ──


async def test_health_values_are_for_health_holders_and_their_reading_is_logged(
    client, charity, staff, household, make_user
):
    team = await astaff(charity, make_user, "team@example.org", PROGRAM, "orphans.edit")
    made = await make_file(client, charity, staff, household)
    visits, wellbeing = f"/{made['id']}/visits", f"/{made['id']}/wellbeing"
    form = await send(client, "POST", charity, staff, wellbeing, {**WELLBEING, "health": 1, "psychosocial": 2})
    assert (form.json()["health"], form.json()["urgent_areas"]) == (1, ["health"])
    seen = await send(client, "POST", charity, staff, visits, {**VISIT, "health_status": "poor"})
    assert seen.json()["health_status"] == "poor"
    logs = OrphanAccessLog.objects.filter(orphan_ref=made["id"], action="health")
    assert sorted([row.detail async for row in logs]) == ["visits", "wellbeing"]
    [row] = (await send(client, "GET", charity, team, wellbeing)).json()
    assert (row["health"], row["psychosocial"], row["nutrition"], row["urgent_areas"]) == (None, None, 3, [])
    [visit] = (await send(client, "GET", charity, team, visits)).json()
    assert visit["health_status"] is None
    assert not await logs.filter(user_ref=team.id).aexists()


async def test_an_urgent_area_opens_a_task_and_tells_the_team(client, charity, staff, decider, household):
    made = await make_file(client, charity, staff, household, responsible_worker_id=str(staff.id))
    path = f"/{made['id']}/wellbeing"
    assert (await send(client, "POST", charity, staff, path, {**WELLBEING, "nutrition": 5})).status_code == 422
    form = await send(client, "POST", charity, staff, path, {**WELLBEING, "nutrition": 1})
    assert form.json()["urgent_areas"] == ["nutrition"]
    task = await OrphanTask.objects.aget(orphan_id=made["id"], kind="urgent_wellbeing")
    assert (task.assigned_to_id, task.status) == (staff.id, "open")
    assert {_ref(staff), _ref(decider)} <= await _told("task_opened")
    mails = [m async for m in OutboundEmail.objects.filter(autonotify_sends__rule_key="orphans.task_opened")]
    assert mails
    for mail in mails:  # the file number and nothing else about the child
        assert made["file_number"] in mail.subject
        assert "Sara" not in mail.subject + mail.body_text and "nutrition" not in mail.body_text
    close = f"/{made['id']}/tasks/{task.id}/close"
    short = await send(client, "POST", charity, staff, close, {"note": "ok"})
    assert (short.status_code, short.json()["detail"]) == (400, "error.orphans.note_required")
    assert (await send(client, "POST", charity, staff, close, {"note": "Food given"})).json()["status"] == "done"
    assert (await send(client, "POST", charity, staff, close, {"note": "Food given"})).status_code == 409


# ── who is told ──


async def test_visit_reminders_go_to_the_worker_and_then_to_the_deciders(client, charity, staff, decider, household):
    due = await make_file(client, charity, staff, household, responsible_worker_id=str(staff.id))
    late = await make_file(client, charity, staff, household, child=BROTHER, responsible_worker_id=str(staff.id))
    for made, days in ((due, 7), (late, -7)):
        await OrphanFile.objects.filter(pk=made["id"]).aupdate(next_visit_date=date.today() + timedelta(days=days))
    await _tick(charity)
    assert await _told("visit_due") == {_ref(staff)}
    assert {_ref(staff), _ref(decider)} <= await _told("visit_overdue")
    records = {row.record_id async for row in AutoNotifySend.objects.filter(rule_key="orphans.visit_overdue")}
    assert records == {late["id"]}


async def test_an_expiring_document_tells_the_worker_and_the_deciders(client, charity, staff, decider, household):
    made = await make_file(client, charity, staff, household, responsible_worker_id=str(staff.id))
    body = {"present": True, "valid_until": (date.today() + timedelta(days=30)).isoformat()}
    path = f"/{made['id']}/documents/student_certificate"
    assert (await send(client, "PUT", charity, staff, path, body)).status_code == 200
    await _tick(charity)
    assert {_ref(staff), _ref(decider)} <= await _told("document_expiring")


async def test_nobody_outside_the_programme_is_told_about_a_file(client, charity, staff, decider, household, make_user):
    """A responsible worker who lost `orphans.program`, and someone who holds only the decision permission: a notice
    names the child's file number."""
    worker = await astaff(charity, make_user, "former@example.org", PROGRAM, "orphans.edit")
    only_decides = await astaff(charity, make_user, "decides@example.org", "orphans.decide")
    made, _ = await submitted_file(client, charity, staff, household, responsible_worker_id=str(worker.id))
    goal = {"area": "health", "goal": "Check-up", "responsible_id": str(worker.id),
            "next_review_on": date.today().isoformat()}  # fmt: skip
    assert (await send(client, "POST", charity, staff, f"/{made['id']}/goals", goal)).status_code == 201
    role = await sync_to_async(role_of)(worker, charity)
    await sync_to_async(set_permissions)(role, "beneficiaries.view")
    await OrphanFile.objects.filter(pk=made["id"]).aupdate(next_visit_date=date.today() + timedelta(days=7))
    form = {**WELLBEING, "nutrition": 1}
    assert (await send(client, "POST", charity, staff, f"/{made['id']}/wellbeing", form)).status_code == 201
    await _tick(charity)
    told = {row.recipient_ref async for row in AutoNotifySend.objects.filter(rule_key__startswith="orphans.")}
    assert _ref(decider) in told
    assert not {_ref(worker), _ref(only_decides)} & told


async def test_a_waiting_decision_is_told_to_everyone_but_its_preparer(client, charity, decider, household, staff):
    role = await sync_to_async(role_of)(staff, charity)
    await sync_to_async(set_permissions)(role, *TEAM, "orphans.decide")
    await submitted_file(client, charity, staff, household)
    told = await _told("decision_waiting")
    assert _ref(decider) in told and _ref(staff) not in told


# ── goals ──


async def test_goals_are_reviewed_and_never_emptied(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/goals"
    goal = (await send(client, "POST", charity, staff, path, {"area": "education", "goal": "Enrol at school"})).json()
    assert goal["file_number"] == made["file_number"] and goal["next_review_on"]
    one = f"{path}/{goal['id']}"
    reviewed = await send(client, "PATCH", charity, staff, one, {"status": "in_progress", "reviewed": True})
    assert reviewed.json()["last_reviewed_on"] and reviewed.json()["status"] == "in_progress"
    kept = (await send(client, "PATCH", charity, staff, one, {"status": None, "area": None, "goal": None})).json()
    assert (kept["status"], kept["area"], kept["goal"]) == ("in_progress", "education", "Enrol at school")
    assert (await send(client, "PATCH", charity, staff, one, {"status": ""})).status_code == 422
    blank = await send(client, "PATCH", charity, staff, one, {"goal": "   "})
    assert (blank.status_code, blank.json()["detail"]) == (400, "error.orphans.goal_required")


async def test_a_childs_goal_stays_on_that_childs_file(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    sibling = await make_file(client, charity, staff, household, child=BROTHER)
    own = {"area": "health", "goal": "Check-up"}
    shared = {"area": "income", "goal": "Work", "for_child": False}
    ids = [
        (await send(client, "POST", charity, staff, f"/{made['id']}/goals", body)).json()["id"]
        for body in (own, shared)
    ]
    listed = (await send(client, "GET", charity, staff, f"/{sibling['id']}/goals")).json()
    assert [goal["id"] for goal in listed] == [ids[1]]
    assert (await send(client, "PATCH", charity, staff, f"/{sibling['id']}/goals/{ids[0]}", own)).status_code == 404


async def test_a_goals_responsible_is_active_staff_of_the_programme(client, charity, staff, household, make_user):
    made = await make_file(client, charity, staff, household)
    outsider = await astaff(charity, make_user, "accounts@example.org", "beneficiaries.view")
    left = await astaff(charity, make_user, "left@example.org", PROGRAM)
    await Membership.objects.filter(user=left, charity=charity).aupdate(status=Membership.Status.SUSPENDED)
    colleague = await astaff(charity, make_user, "colleague@example.org", PROGRAM)
    for person, expected in ((outsider, 400), (left, 400), (colleague, 201)):
        body = {"area": "education", "goal": "Enrol", "responsible_id": str(person.id)}
        assert (await send(client, "POST", charity, staff, f"/{made['id']}/goals", body)).status_code == expected


# ── complaints about cut support ──


async def test_a_complaint_about_cut_support_opens_one_review(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    complaint = await BeneficiaryFeedback.objects.acreate(
        charity=charity, beneficiary_id=made["child_id"], type="support_cut", message="The support stopped"
    )

    async def reviews() -> list[OrphanTask]:
        return [t async for t in OrphanTask.objects.filter(orphan_id=made["id"], kind="complaint_review")]

    [task] = await reviews()
    assert task.feedback_id == complaint.id and "stopped" not in task.note
    await send(client, "POST", charity, staff, f"/{made['id']}/tasks/{task.id}/close", {"note": "Looked into"})
    complaint.status = "resolved"
    await complaint.asave()
    assert len(await reviews()) == 1
    # Filed as something else at first, and by the mother: a review once it is about cut support.
    mother = await Beneficiary.objects.acreate(charity=charity, household=household, first_name="Mary")
    other = await BeneficiaryFeedback.objects.acreate(
        charity=charity, beneficiary=mother, type="suggestion", message="Text"
    )
    assert len(await reviews()) == 1
    other.type = "support_cut"
    await other.asave()
    assert {t.feedback_id for t in await reviews()} == {complaint.id, other.id}


# ── supervision ──


async def test_the_supervisor_sees_late_visits_and_files_nobody_updated(client, charity, staff, household):
    old = timezone.now() - timedelta(days=6 * 31 + 45)
    made = [
        await make_file(client, charity, staff, household, child={"first_name": name, "date_of_birth": born})
        for name, born in (("Late", "2011-01-01"), ("Stale", "2012-02-02"), ("Recent", "2013-03-03"),
                           ("Closed", "2014-04-04"))
    ]  # fmt: skip
    late, stale, recent, closed = (row["id"] for row in made)
    await OrphanFile.objects.filter(pk=late).aupdate(next_visit_date=date.today() - timedelta(days=3))
    await OrphanFile.objects.filter(pk__in=[stale, recent, closed]).aupdate(
        status="active", created_at=old, intake_date=old.date(), next_visit_date=None
    )
    await OrphanFile.objects.filter(pk=closed).aupdate(status="exited")
    await OrphanVisit.objects.acreate(
        charity=charity, orphan_id=recent, kind="presence", outcome="done", visit_date=date.today()
    )
    # A visit that could not be made is no news of the child.
    await OrphanVisit.objects.acreate(
        charity=charity, orphan_id=stale, kind="presence", outcome="not_possible", not_possible_reason="no_access",
        visit_date=date.today(),
    )  # fmt: skip
    seen = (await send(client, "GET", charity, staff, "/supervision")).json()
    assert [row["orphan_id"] for row in seen["visits_overdue"]] == [late]
    assert [row["orphan_id"] for row in seen["stale_files"]] == [stale]
    assert (seen["counts"]["visits_overdue"], seen["counts"]["stale_files"]) == (1, 1)
    window = {"start": (date.today() - timedelta(days=10)).isoformat(), "end": date.today().isoformat()}
    plan = await send(client, "GET", charity, staff, "/visit-plan", params=window)
    assert [row["orphan_id"] for row in plan.json()] == [late]
