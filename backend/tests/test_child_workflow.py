"""The programme status of a child's file: intake visit, submit, a decision by a second person, suspension, exit,
the waiting list and its score."""

from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.assessments.models import AssessmentAccessLog, AssessmentMember, AssessmentRound, HouseholdAssessment
from apps.orphans import classify, scoring
from apps.orphans.dates import charity_today
from apps.orphans.models import OrphanDecision, OrphanFile, OrphanGoal, OrphanScore, OrphanSettings, OrphanTask
from tests.child_files import (
    BROTHER,
    PROGRAM,
    TEAM,
    WELLBEING,
    YESTERDAY,
    accepted_file,
    approve,
    astaff,
    make_file,
    modules_on,
    new_household,
    record_visit,
    send,
    staff_with,
    submitted_file,
)
from tests.people import unlock_orphans

pytestmark = pytest.mark.django_db(transaction=True)

EXIT = {"kind": "exit", "reason": "self_sufficient", "note": "The family manages"}
SUSPEND = {"kind": "suspend", "reason": "unreachable", "note": "The family moved"}


@pytest.fixture
def staff(charity, make_user):
    """Prepares files, and holds the decision permission too: their own files must still go to someone else."""
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM, "orphans.decide")


@pytest.fixture
def decider(charity, make_user):
    return staff_with(charity, make_user, "decider@example.org", PROGRAM, "orphans.decide")


@pytest.fixture
def household(charity):
    return new_household(charity)


def _assessment(charity, household, *, previous=None, days_ago: int = 2, **fields):
    round_, _ = AssessmentRound.objects.get_or_create(charity=charity, name="Visits", defaults={"code_prefix": "HHA"})
    if previous is not None:
        HouseholdAssessment.objects.filter(pk=previous.pk).update(is_latest=False)
    return HouseholdAssessment.objects.create(
        charity=charity, household=household, round=round_, code="HHA-001", number=1,
        version=previous.version + 1 if previous else 1, previous=previous,
        visit_date=date.today() - timedelta(days=days_ago), **fields,
    )  # fmt: skip


async def _status(made) -> str:
    return (await OrphanFile.objects.aget(pk=made["id"])).status


async def _refused(response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["detail"]) == (status, f"error.orphans.{code}")


async def _propose(client, charity, user, made, body) -> dict:
    response = await send(client, "POST", charity, user, f"/{made['id']}/proposals", body)
    assert response.status_code == 201, response.text
    return response.json()


async def _decided(client, charity, staff, decider, made, body) -> None:
    proposal = await _propose(client, charity, staff, made, body)
    assert (await approve(client, charity, decider, proposal["id"])).status_code == 200


# ── intake and submitting ──


async def test_a_done_intake_visit_moves_a_candidate_on(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    before = (await OrphanFile.objects.aget(pk=made["id"])).next_visit_date
    await record_visit(client, charity, staff, made["id"], outcome="not_possible", not_possible_reason="family_moved")
    orphan = await OrphanFile.objects.aget(pk=made["id"])
    assert (orphan.status, orphan.next_visit_date) == ("candidate", before)
    await record_visit(client, charity, staff, made["id"])
    orphan = await OrphanFile.objects.aget(pk=made["id"])
    assert orphan.status == "in_verification"
    assert orphan.next_visit_date == classify.add_months(date.fromisoformat(YESTERDAY), 6)


async def test_submitting_needs_a_done_intake_visit(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/submit"
    await _refused(await send(client, "POST", charity, staff, path, {}), 409, "transition_not_allowed")
    await OrphanFile.objects.filter(pk=made["id"]).aupdate(status="in_verification")
    await _refused(await send(client, "POST", charity, staff, path, {}), 409, "intake_visit_required")
    await record_visit(client, charity, staff, made["id"])
    decision = (await send(client, "POST", charity, staff, path, {"note": "Ready"})).json()
    assert (decision["kind"], decision["outcome"]) == ("accept_or_reject", "pending")
    assert "no_household_assessment" in decision["warnings"]
    assert decision["can"] == {"decide": False, "cancel": True}
    assert await _status(made) == "awaiting_decision"


# ── a second person decides ──


async def test_nobody_decides_on_what_they_prepared_not_even_the_owner(
    client, charity, owner_user, decider, household, staff
):
    await sync_to_async(unlock_orphans)(owner_user, charity)
    made, decision = await submitted_file(client, charity, owner_user, household)
    body = {"to_status": "active", "note": "My own decision"}
    await _refused(await approve(client, charity, owner_user, decision["id"], **body), 403, "decider_is_preparer")
    by_status = await send(
        client, "POST", charity, owner_user, f"/{made['id']}/status", {"status": "active", "note": "My own"}
    )
    await _refused(by_status, 403, "decider_is_preparer")
    patched = await send(client, "PATCH", charity, owner_user, f"/{made['id']}", {"status": "active"})
    assert patched.status_code == 422  # editing a file has no status at all
    assert await _status(made) == "awaiting_decision"
    done = await approve(client, charity, decider, decision["id"], **body)
    assert (done.status_code, done.json()["outcome"]) == (200, "approved")
    orphan = await OrphanFile.objects.aget(pk=made["id"])
    assert orphan.status == "active" and orphan.waiting_since is not None
    await _refused(await approve(client, charity, decider, decision["id"], **body), 409, "decision_closed")


async def test_an_editor_without_the_decision_permission_cannot_decide(client, charity, staff, household, make_user):
    editor = await astaff(charity, make_user, "editor@example.org", PROGRAM, "orphans.edit")
    made, decision = await submitted_file(client, charity, staff, household)
    for action in ("approve", "return", "decline"):
        body = {"note": "No"} if action != "approve" else {"to_status": "active", "note": "Yes"}
        answer = await send(client, "POST", charity, editor, f"/decisions/{decision['id']}/{action}", body)
        assert answer.status_code == 403, action
    assert await _status(made) == "awaiting_decision"


async def test_another_organizations_decider_finds_no_decision(
    client, charity, other_charity, staff, household, make_user
):
    await sync_to_async(modules_on)(other_charity)
    stranger = await astaff(other_charity, make_user, "stranger@example.org", PROGRAM, "orphans.decide")
    made, decision = await submitted_file(client, charity, staff, household)
    body = {"to_status": "active", "note": "Elsewhere"}
    assert (await approve(client, other_charity, stranger, decision["id"], **body)).status_code == 404
    assert (await approve(client, charity, stranger, decision["id"], **body)).status_code == 403
    assert await _status(made) == "awaiting_decision"


async def test_a_rejection_needs_a_reason_and_an_acceptance_a_note(client, charity, staff, decider, household):
    made, decision = await submitted_file(client, charity, staff, household)
    for body, code in (
        ({"to_status": "not_eligible"}, "reason_required"),
        ({"to_status": "not_eligible", "reason": "other"}, "note_required"),
        ({"to_status": "active", "reason": "unreachable", "note": "x y z"}, "reason_not_allowed"),
        ({"to_status": "active"}, "note_required"),
        ({}, "invalid_target"),
    ):
        await _refused(await approve(client, charity, decider, decision["id"], **body), 400, code)
    rejected = await approve(
        client, charity, decider, decision["id"], to_status="not_eligible", reason="class_not_accepted"
    )
    assert rejected.status_code == 200 and await _status(made) == "not_eligible"
    items = (await send(client, "GET", charity, staff, "/open-items")).json()
    assert made["id"] not in [item["id"] for item in items]


async def test_a_returned_or_withdrawn_file_goes_back_to_verification(client, charity, staff, decider, household):
    made, decision = await submitted_file(client, charity, staff, household)
    path = f"/decisions/{decision['id']}"
    await _refused(await send(client, "POST", charity, staff, f"{path}/return", {"note": "My own file"}), 403,
                   "decider_is_preparer")  # fmt: skip
    returned = await send(client, "POST", charity, decider, f"{path}/return", {"note": "Documents missing"})
    assert (returned.status_code, returned.json()["outcome"]) == (200, "returned")
    assert await _status(made) == "in_verification"
    again = (await send(client, "POST", charity, staff, f"/{made['id']}/submit", {})).json()
    withdrawn = await send(client, "POST", charity, staff, f"/decisions/{again['id']}/cancel")
    assert (withdrawn.status_code, withdrawn.json()["outcome"]) == (200, "cancelled")
    assert await _status(made) == "in_verification"


async def test_the_status_route_is_a_door_into_the_same_steps(client, charity, staff, decider, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/status"
    suspend = {"status": "suspended", "reason": "unreachable"}
    await _refused(await send(client, "POST", charity, staff, path, suspend), 409, "transition_not_allowed")
    await record_visit(client, charity, staff, made["id"])
    submitted = await send(client, "POST", charity, staff, path, {"status": "awaiting_decision"})
    assert submitted.status_code == 200 and submitted.json()["workflow"]["step"] == "submitted"
    reject = {"status": "not_eligible", "reason": "class_not_accepted"}
    await _refused(await send(client, "POST", charity, staff, path, reject), 403, "decider_is_preparer")
    decided = await send(client, "POST", charity, decider, path, reject)
    assert decided.status_code == 200 and decided.json()["status"] == "not_eligible"


# ── suspension, exit, readmission ──


async def test_a_suspension_asks_for_a_decision_in_three_months(client, charity, staff, decider, household):
    made = await accepted_file(client, charity, staff, decider, household)
    empty = await send(client, "POST", charity, staff, f"/{made['id']}/proposals", {"kind": "suspend"})
    await _refused(empty, 400, "reason_required")
    proposal = await _propose(client, charity, staff, made, SUSPEND)
    await _refused(await approve(client, charity, staff, proposal["id"]), 403, "decider_is_preparer")
    done = await approve(client, charity, decider, proposal["id"])
    task = await OrphanTask.objects.aget(orphan_id=made["id"], kind="suspension_decision")
    assert (task.status, task.due_on.isoformat()) == ("open", done.json()["decide_by"])
    assert 88 <= (task.due_on - date.today()).days <= 93
    assert (await send(client, "GET", charity, staff, "/waiting-list")).json()["count"] == 0
    by_hand = await send(
        client, "POST", charity, staff, f"/{made['id']}/tasks/{task.id}/close", {"note": "Closed by hand"}
    )
    await _refused(by_hand, 409, "task_closes_by_decision")
    await _decided(client, charity, staff, decider, made, {"kind": "reinstate", "note": "Found again"})
    assert await _status(made) == "active"
    assert (await OrphanTask.objects.aget(pk=task.id)).status == "done"
    assert (await send(client, "GET", charity, staff, "/waiting-list")).json()["count"] == 1


async def test_time_spent_suspended_is_not_waiting(client, charity, staff, decider, household):
    made = await accepted_file(client, charity, staff, decider, household)
    today = await sync_to_async(charity_today)(charity)
    await OrphanFile.objects.filter(pk=made["id"]).aupdate(waiting_since=today - timedelta(days=100))
    await _decided(client, charity, staff, decider, made, SUSPEND)
    await OrphanDecision.objects.filter(orphan_id=made["id"], kind="suspend").aupdate(
        decided_at=timezone.now() - timedelta(days=40)
    )
    await _decided(client, charity, staff, decider, made, {"kind": "reinstate", "note": "Found again"})
    assert (await OrphanFile.objects.aget(pk=made["id"])).waiting_since == today - timedelta(days=60)


async def test_an_exit_closes_the_files_work_and_readmission_starts_over(client, charity, staff, decider, household):
    made = await accepted_file(client, charity, staff, decider, household)
    declined = await _propose(client, charity, staff, made, EXIT)
    answer = await send(client, "POST", charity, decider, f"/decisions/{declined['id']}/decline", {"note": "Too early"})
    assert answer.json()["outcome"] == "declined" and await _status(made) == "active"

    task = await OrphanTask.objects.acreate(charity=charity, orphan_id=made["id"], kind="urgent_wellbeing")
    goals = f"/{made['id']}/goals"
    child_goal = (await send(client, "POST", charity, staff, goals, {"area": "health", "goal": "Check-up"})).json()
    family = {"area": "income", "goal": "Work", "for_child": False}
    family_goal = (await send(client, "POST", charity, staff, goals, family)).json()
    await _decided(client, charity, staff, decider, made, EXIT)
    orphan = await OrphanFile.objects.aget(pk=made["id"])
    assert (orphan.status, orphan.waiting_since) == ("exited", None)
    assert (await OrphanTask.objects.aget(pk=task.pk)).status == "cancelled"
    statuses = {str(g.pk): g.status async for g in OrphanGoal.objects.filter(charity=charity)}
    assert statuses == {child_goal["id"]: "cancelled", family_goal["id"]: "planned"}

    await _decided(client, charity, staff, decider, made, {"kind": "readmit", "note": "Asked again"})
    assert await _status(made) == "candidate"
    # The intake visit of the first time does not count for the second.
    missing = (await send(client, "GET", charity, staff, "/supervision")).json()["intake_visit_missing"]
    assert [row["orphan_id"] for row in missing] == [made["id"]]


async def test_a_remarried_mother_means_a_new_visit_before_any_exit(client, charity, staff, decider, household):
    first = await sync_to_async(_assessment)(charity, household, days_ago=40)
    made = await accepted_file(client, charity, staff, decider, household)
    leave = {"kind": "exit", "reason": "mother_remarried_no_need", "note": "No need any more"}
    proposals = f"/{made['id']}/proposals"
    await _refused(await send(client, "POST", charity, staff, proposals, leave), 409, "reassessment_required")
    task = await send(client, "POST", charity, staff, f"/{made['id']}/mother-remarried", {})
    assert (task.status_code, task.json()["kind"]) == (201, "reassessment")
    assert await _status(made) == "active"
    # A correction of the old visit is not a new one.
    corrected = await sync_to_async(_assessment)(charity, household, previous=first, days_ago=40)
    await _refused(await send(client, "POST", charity, staff, proposals, leave), 409, "reassessment_required")
    await sync_to_async(_assessment)(charity, household, previous=corrected, days_ago=0)
    assert (await OrphanTask.objects.aget(orphan_id=made["id"], kind="reassessment")).status == "done"
    assert (await send(client, "POST", charity, staff, proposals, leave)).status_code == 201


# ── the waiting list ──


async def test_only_an_accepted_file_waits(client, charity, staff, decider, household):
    made, decision = await submitted_file(client, charity, staff, household)
    waiting = {"on_waiting_list": True}
    assert (await send(client, "PATCH", charity, staff, f"/{made['id']}", waiting)).status_code == 409
    off = await approve(
        client, charity, decider, decision["id"], to_status="active", note="Suitable", join_waiting_list=False
    )
    assert off.status_code == 200

    async def count() -> int:
        return (await send(client, "GET", charity, staff, "/waiting-list")).json()["count"]

    assert await count() == 0
    assert (await send(client, "PATCH", charity, staff, f"/{made['id']}", waiting)).status_code == 200
    assert await count() == 1
    await send(client, "PATCH", charity, staff, f"/{made['id']}", {"on_waiting_list": False})
    assert await count() == 0


async def test_the_list_goes_by_score_then_by_the_longest_wait(client, charity, staff):
    # base score, days waiting, status → 95 days of waiting add 6 points.
    setups = [(50, 95, "active"), (56, 10, "active"), (70, 5, "active"), (None, 400, "active"), (90, 1, "suspended")]
    ids = []
    for index, (base, days, status) in enumerate(setups):
        home = await sync_to_async(new_household)(charity, f"H-9-{index}")
        made = await make_file(client, charity, staff, home)
        ids.append(made["id"])
        await OrphanFile.objects.filter(pk=made["id"]).aupdate(
            status=status, waiting_since=date.today() - timedelta(days=days)
        )
        await OrphanScore.objects.aupdate_or_create(
            orphan_id=made["id"], defaults={"charity": charity, "scored": base is not None, "base": base}
        )
    listed = (await send(client, "GET", charity, staff, "/waiting-list")).json()
    assert [row["id"] for row in listed["items"]] == [ids[2], ids[0], ids[1], ids[3]]
    assert [row["score"] for row in listed["items"]] == [70, 56, 56, None]
    assert listed["items"][3]["scored"] is False
    short = await send(client, "GET", charity, staff, "/waiting-list", params={"limit": 1})
    assert [row["rank"] for row in short.json()["items"]] == [1]


def test_waiting_points_are_capped():
    rules = OrphanSettings(waiting_points_per_month=2, waiting_points_max=20)
    orphan = OrphanFile(status="active", waiting_since=date(2020, 1, 1))
    assert scoring.waiting_points(orphan, rules, date(2026, 12, 1)) == 20
    orphan.waiting_since = date(2026, 9, 1)
    assert scoring.waiting_points(orphan, rules, date(2026, 12, 1)) == 6
    orphan.waiting_since = None
    assert scoring.waiting_points(orphan, rules, date(2026, 12, 1)) == 0


# ── the score ──


def _criteria(score: dict) -> dict:
    return {criterion["key"]: criterion for criterion in score["explanation"]["criteria"]}


async def test_without_an_assessment_there_is_no_score(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    score = (await send(client, "GET", charity, staff, f"/{made['id']}/score")).json()
    assert (score["scored"], score["total"], score["decides_nothing"]) == (False, None, True)


async def test_the_explanation_hides_what_the_reader_may_not_open(client, charity, staff, owner_user, household):
    made = await make_file(client, charity, staff, household)
    await sync_to_async(_assessment)(
        charity, household, monthly_income_band="none", housing_type="rent", chronic_illness="yes", total_members=6,
        working_members=0,
    )  # fmt: skip
    path = f"/{made['id']}/score"
    seen = (await send(client, "GET", charity, staff, path)).json()
    for key in ("financial", "health_education"):
        assert _criteria(seen)[key]["has_hidden"] is True, key
        # Points of a hidden answer would give the answer away.
        assert not {"raw", "points"} & set(_criteria(seen)[key]), key
    assert "monthly_income_band" not in str(seen) and "health_need" not in str(seen)
    assert _criteria(seen)["housing"]["points"] > 0
    assert not await AssessmentAccessLog.objects.filter(charity=charity, user=staff).aexists()
    await sync_to_async(unlock_orphans)(owner_user, charity)
    whole = (await send(client, "GET", charity, owner_user, path)).json()
    assert "monthly_income_band" in str(whole) and "health_need" in str(whole)
    assert whole["total"] == seen["total"]
    log = await AssessmentAccessLog.objects.aget(charity=charity, user=owner_user)
    assert log.groups == ["health"]


async def test_illness_and_disability_score_the_same(client, charity, staff, household):
    """Else the total would tell which of the two a household has."""
    made = await make_file(client, charity, staff, household)
    orphan = await OrphanFile.objects.select_related("child", "charity").aget(pk=made["id"])
    illness = await sync_to_async(_assessment)(charity, household, chronic_illness="yes")
    by_illness = (await sync_to_async(scoring.recompute)(orphan)).base
    await sync_to_async(_assessment)(charity, household, previous=illness, wg_walking="cannot_do")
    assert (await sync_to_async(scoring.recompute)(orphan)).base == by_illness


async def test_the_roster_counts_when_the_family_size_is_empty(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    orphan = await OrphanFile.objects.select_related("child", "charity").aget(pk=made["id"])
    empty = await sync_to_async(_assessment)(charity, household, working_members=0)
    alone = (await sync_to_async(scoring.recompute)(orphan)).base
    for position in range(4):
        await AssessmentMember.objects.acreate(assessment=empty, position=position, given_name=f"Person {position}")
    assert (await sync_to_async(scoring.recompute)(orphan)).base > alone


async def test_new_weights_score_every_file_again(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    sibling = await make_file(client, charity, staff, household, child=BROTHER)
    await sync_to_async(_assessment)(charity, household, monthly_income_band="none")

    async def bases() -> list:
        rows = OrphanScore.objects.filter(orphan_id__in=[made["id"], sibling["id"]])
        return [row.base async for row in rows.order_by("orphan_id")]

    before = await bases()
    weights = {"orphanhood": 0, "financial": 100, "family_size": 0, "housing": 0, "health_education": 0}
    saved = await send(client, "PUT", charity, staff, "/settings", {"score_weights": weights})
    assert saved.status_code == 200 and saved.json()["score_weights"] == weights
    after = await bases()
    assert len(before) == len(after) == 2 and all(a != b for a, b in zip(before, after, strict=True))


async def test_the_wellbeing_form_never_moves_the_score(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    await sync_to_async(_assessment)(charity, household, monthly_income_band="under_5000")
    before = await OrphanScore.objects.aget(orphan_id=made["id"])
    worst = {key: 1 if key != "assessed_on" else value for key, value in WELLBEING.items()}
    assert (await send(client, "POST", charity, staff, f"/{made['id']}/wellbeing", worst)).status_code == 201
    orphan = await OrphanFile.objects.select_related("child", "charity").aget(pk=made["id"])
    after = await sync_to_async(scoring.recompute)(orphan)
    assert (after.base, after.explanation) == (before.base, before.explanation)
