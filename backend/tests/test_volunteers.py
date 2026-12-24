"""Volunteers: records, their status, what is hidden from whom, papers, and the age rule."""

from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.teams.models import Team
from apps.tenants.models import Membership
from apps.uploads import links
from apps.volunteers import minors
from apps.volunteers.models import Volunteer, VolunteerDocument, VolunteerRole, VolunteerStatusLog
from apps.volunteers.sensitive import VOLUNTEER_SENSITIVE_FIELDS
from apps.volunteers.services import compute_status, mark_task_activity
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.task_helpers import new_board, new_task, url
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)

PERSON = {"first_name": "Helper", "last_name": "Example", "email": "helper@example.org"}
UNDER_AGE = "error.volunteers.under_minimum_age"
PRIVATE = {field: f"private {field}" for field in VOLUNTEER_SENSITIVE_FIELDS} | {"national_id_number": "TEST-0001"}


@pytest.fixture(autouse=True)
def _module_on(charity, other_charity):
    for organization in (charity, other_charity):
        switch_modules(organization, volunteers=True)


@pytest.fixture
def volunteer(charity):
    return new_volunteer(charity)


@pytest.fixture
def member(charity, make_user):
    def make(name, *codenames):
        return member_with(charity, make_user, f"{name}@example.org", *codenames)

    return make


def new_volunteer(charity, code: str = "V-1", **fields) -> Volunteer:
    return Volunteer.objects.create(
        charity=charity, code=code, **{**PERSON, "email": f"{code.lower()}@example.org", **fields}
    )


def years_ago(years: int, days: int = 0) -> date:
    today = timezone.localdate()
    try:
        return today.replace(year=today.year - years) + timedelta(days=days)
    except ValueError:  # 29 February
        return today.replace(year=today.year - years, day=28) + timedelta(days=days)


def link(path: str) -> str:
    return "/api/v1" + path.split("/api/v1", 1)[1]


# ── records ──


async def test_a_record_is_made_changed_and_deleted_softly(client, charity, other_charity, owner_user):
    headers, path = auth_headers(owner_user), url(charity, "/volunteers")
    made = await client.post(path, json=PERSON, headers=headers)
    assert made.status_code == 201, made.text
    assert made.json()["status"] == "applied" and made.json()["code"].startswith("V-")
    twice = await client.post(path, json=PERSON, headers=headers)
    assert (twice.status_code, twice.json()["detail"]) == (400, "error.volunteer.email_exists")
    # The same person may help another organization, and that record is not reachable from this one.
    foreign = await sync_to_async(new_volunteer)(other_charity, email=PERSON["email"])
    one = f"{path}/{made.json()['id']}"
    for method in ("GET", "DELETE"):
        assert (await client.request(method, f"{path}/{foreign.id}", headers=headers)).status_code == 404

    changed = await client.patch(one, json={"city": "Sampletown"}, headers=headers)
    assert (changed.json()["city"], changed.json()["first_name"]) == ("Sampletown", "Helper")
    assert (await client.delete(one, headers=headers)).status_code == 204
    assert (await client.get(one, headers=headers)).status_code == 404
    assert (await client.get(path, headers=headers)).json()["count"] == 0
    assert (await Volunteer.objects.aget(id=made.json()["id"])).is_deleted
    # The deleted record keeps its address: a plain refusal, for a new record and for an edit.
    again = await client.post(path, json=PERSON, headers=headers)
    assert (again.status_code, again.json()["detail"]) == (400, "error.volunteer.email_exists")
    other = await client.post(path, json={**PERSON, "email": "other@example.org"}, headers=headers)
    moved = await client.patch(f"{path}/{other.json()['id']}", json={"email": PERSON["email"]}, headers=headers)
    assert (moved.status_code, moved.json()["detail"]) == (400, "error.volunteer.email_exists")


async def test_each_right_opens_its_own_routes_only(client, charity, member, outsider_user, volunteer):
    one = f"/volunteers/{volunteer.id}"
    calls = {
        "volunteers.view": [("GET", "/volunteers", None), ("GET", one, None), ("GET", f"{one}/status-log", None),
                            ("GET", f"{one}/age", None), ("GET", "/volunteer-roles", None)],
        "volunteers.create": [("POST", "/volunteers", {**PERSON, "email": "new@example.org"})],
        "volunteers.edit": [("PATCH", one, {"city": "X"}), ("POST", f"{one}/skills", {"name": "Cooking"}),
                            ("POST", f"{one}/references", {"name": "Referee"}),
                            ("POST", "/volunteer-roles", {"name": "Gardener"})],
        "volunteers.export": [("GET", "/volunteers/export.csv", None)],
        "volunteers.verify_dob": [("POST", f"{one}/date-of-birth/verify", {"date_of_birth": "1990-01-01"}),
                                  ("DELETE", f"{one}/date-of-birth/verify", None)],
        "volunteers.change_status": [("POST", f"{one}/transition", {"to_status": "under_review"})],
        "volunteers.delete": [("DELETE", one, None)],
    }  # fmt: skip
    people = {right: await sync_to_async(member)(right, right) for right in calls}
    everything = [call for some in calls.values() for call in some]
    # `volunteers.edit` may change the status as well.
    also = {("volunteers.edit", f"{one}/transition")}
    for method, path, body in everything:
        assert (await client.request(method, url(charity, path), json=body)).status_code == 401
        for user in (outsider_user, *(p for r, p in people.items() if (method, path, body) not in calls[r])):
            if (user.email.removesuffix("@example.org"), path) in also:
                continue
            response = await client.request(method, url(charity, path), json=body, headers=auth_headers(user))
            assert response.status_code == 403, (user.email, method, path)
    for right, some in calls.items():
        for method, path, body in some:
            response = await client.request(method, url(charity, path), json=body, headers=auth_headers(people[right]))
            assert response.status_code < 300, (right, method, path, response.text)


async def test_with_the_module_off_there_are_no_volunteers(client, charity, owner_user, volunteer):
    await sync_to_async(switch_modules)(charity, volunteers=False)
    for path in (
        "/volunteers",
        f"/volunteers/{volunteer.id}/age",
        "/volunteer-roles",
        "/volunteers/import/template.xlsx",
    ):
        response = await client.get(url(charity, path), headers=auth_headers(owner_user))
        assert (response.status_code, response.json()["detail"]) == (403, "error.platform.module_disabled"), path


# ── what is hidden ──


async def test_private_fields_and_the_birth_date_reach_only_their_readers(client, charity, owner_user, member):
    volunteer = await sync_to_async(new_volunteer)(charity, date_of_birth=date(1990, 5, 5), **PRIVATE)
    path = url(charity, f"/volunteers/{volunteer.id}")

    async def seen(user):
        body = (await client.get(path, headers=auth_headers(user))).json()
        age = (await client.get(f"{path}/age", headers=auth_headers(user))).json()
        assert body["date_of_birth"] == age["date_of_birth"] and age["age_status"] == "unverified"
        return {field: body[field] for field in PRIVATE}, body["date_of_birth"]

    blank = dict.fromkeys(PRIVATE, "")
    editor = await sync_to_async(member)("editor", "volunteers.view", "volunteers.edit")
    sensitive = await sync_to_async(member)("sensitive", "volunteers.view", "volunteers.view_sensitive")
    verifier = await sync_to_async(member)("verifier", "volunteers.view", "volunteers.verify_dob")
    assert await seen(editor) == (blank, None)
    assert await seen(verifier) == (blank, "1990-05-05")
    assert await seen(sensitive) == await seen(owner_user) == (PRIVATE, "1990-05-05")

    # An editor's form sends the blanks back: what they cannot see they cannot change either.
    sent = {**blank, "date_of_birth": None, "city": "Sampletown"}
    answer = await client.patch(path, json=sent, headers=auth_headers(editor))
    assert answer.status_code == 200 and answer.json()["city"] == "Sampletown"
    assert {f: answer.json()[f] for f in PRIVATE} == blank and answer.json()["date_of_birth"] is None
    await volunteer.arefresh_from_db()
    assert {f: getattr(volunteer, f) for f in PRIVATE} == PRIVATE and volunteer.date_of_birth == date(1990, 5, 5)


async def test_the_risk_status_is_told_only_to_those_who_may_see_it(client, charity, owner_user, member):
    """Everyone else sees "inactive": in the list and its filter, the record, an edit's answer, the log, the export."""
    long_ago = timezone.now() - timedelta(days=200)
    volunteer = await sync_to_async(new_volunteer)(charity, status="risk", approved_at=long_ago)
    await VolunteerStatusLog.objects.acreate(
        volunteer=volunteer, from_status="active", to_status="risk", note="A risk: no contact"
    )
    rights = ("volunteers.view", "volunteers.edit", "volunteers.export")
    plain = await sync_to_async(member)("plain", *rights)
    coordinator = await sync_to_async(member)("coordinator", *rights, "volunteers.view_risk")
    path = url(charity, "/volunteers")
    one = f"{path}/{volunteer.id}"

    async def told(user):
        headers = auth_headers(user)
        filtered = {s: (await client.get(f"{path}?status={s}", headers=headers)).json()["count"]
                    for s in ("risk", "inactive")}  # fmt: skip
        statuses = [
            (await client.get(path, headers=headers)).json()["results"][0]["status"],
            (await client.get(one, headers=headers)).json()["status"],
            (await client.patch(one, json={"city": "X"}, headers=headers)).json()["status"],
            (await client.post(f"{one}/refresh-status", headers=headers)).json()["status"],
            (await client.post(f"{one}/skills", json={"name": "Cooking"}, headers=headers)).json()["status"],
            (await client.get(f"{one}/status-log", headers=headers)).json()[0]["to_status"],
        ]
        export = (await client.get(f"{path}/export.csv", headers=headers)).text
        return filtered, set(statuses), "risk" in export

    assert await told(plain) == ({"risk": 0, "inactive": 1}, {"inactive"}, False)
    log = await client.get(f"{one}/status-log", headers=auth_headers(plain))
    assert "no contact" not in log.text  # what someone typed about a hidden step
    for user in (coordinator, owner_user):
        assert await told(user) == ({"risk": 1, "inactive": 0}, {"risk"}, True)


async def test_an_automatic_move_to_risk_leaves_no_trace_for_others(client, charity, member):
    """The log names automatic moves as such; one between "inactive" and "risk" exists only for who may see the risk."""
    volunteer = await sync_to_async(new_volunteer)(charity, status="active", volunteer_type="continuous")
    plain = auth_headers(await sync_to_async(member)("plain", "volunteers.view"))
    coordinator = auth_headers(await sync_to_async(member)("coordinator", "volunteers.view", "volunteers.view_risk"))
    one = url(charity, f"/volunteers/{volunteer.id}")

    async def refreshed(days, headers):
        """The record before and after a refresh, with the last work so many days ago."""
        worked = timezone.now() - timedelta(days=days)
        await Volunteer.objects.filter(pk=volunteer.pk).aupdate(last_activity_at=worked)
        before = (await client.get(one, headers=headers)).json()
        return before, (await client.post(f"{one}/refresh-status", headers=headers)).json()

    async def log(headers):
        return (await client.get(f"{one}/status-log", headers=headers)).json()

    _, body = await refreshed(45, plain)
    assert body["status"] == "inactive"
    (first,) = shown = await log(plain)
    assert (first["from_status"], first["to_status"]) == ("active", "inactive")
    assert (first["automatic"], first["changed_by_id"], first["changed_by_name"], first["note"]) == (True, None, "", "")

    before, after = await refreshed(120, plain)
    assert after == before  # not even another time of change
    await volunteer.arefresh_from_db()
    assert volunteer.status == "risk"
    assert await log(plain) == shown
    steps = [(e["from_status"], e["to_status"], e["automatic"]) for e in await log(coordinator)]
    assert steps == [("inactive", "risk", True), ("active", "inactive", True)]

    await refreshed(5, plain)
    assert [(e["from_status"], e["to_status"]) for e in await log(plain)] == [
        ("inactive", "active"), ("active", "inactive"),
    ]  # fmt: skip
    await refreshed(5, plain)
    assert len(await log(coordinator)) == 3  # nothing changed, nothing logged


async def test_a_move_by_hand_is_not_called_automatic(client, charity, member):
    volunteer = await sync_to_async(new_volunteer)(charity, status="active")
    rights = ("volunteers.view", "volunteers.change_status", "volunteers.view_risk")
    mover = await sync_to_async(member)("mover", *rights)
    one, headers = url(charity, f"/volunteers/{volunteer.id}"), auth_headers(mover)
    moved = await client.post(f"{one}/transition", json={"to_status": "inactive", "note": "automatic"}, headers=headers)
    assert moved.status_code == 200, moved.text
    (row,) = (await client.get(f"{one}/status-log", headers=headers)).json()
    assert (row["automatic"], row["note"], row["changed_by_id"]) == (False, "automatic", str(mover.pk))


async def test_moves_by_hand_do_not_tell_who_is_at_risk(client, charity, member):
    """Two volunteers that both read "inactive": every answer, field and log row is alike for someone who may move
    them without `volunteers.view_risk`."""
    rights = ("volunteers.view", "volunteers.edit", "volunteers.change_status")
    plain = auth_headers(await sync_to_async(member)("plain", *rights))
    coordinator = auth_headers(await sync_to_async(member)("coordinator", *rights, "volunteers.view_risk"))
    calm, at_risk = [await sync_to_async(new_volunteer)(charity, code, status="active") for code in ("V-1", "V-2")]

    async def move(volunteer, status, headers, note=""):
        path = url(charity, f"/volunteers/{volunteer.id}/transition")
        return await client.post(path, json={"to_status": status, "note": note}, headers=headers)

    async def seen(volunteer):
        path = url(charity, f"/volunteers/{volunteer.id}")
        record = (await client.get(path, headers=plain)).json()
        log = (await client.get(f"{path}/status-log", headers=plain)).json()
        steps = [(e["from_status"], e["to_status"], e["note"], e["automatic"]) for e in log]
        return record["status"], record["leaved_reason"], record["deactivated_at"] is not None, steps

    for volunteer, status in ((calm, "inactive"), (at_risk, "risk")):
        assert (await move(volunteer, status, coordinator, "Why it is so")).status_code == 200
    assert await seen(calm) == await seen(at_risk) == ("inactive", "", True, [("active", "inactive", "", False)])

    # A step nobody else sees changes nothing they see either.
    path = url(charity, f"/volunteers/{at_risk.id}")
    before = (await client.get(path, headers=plain)).json()
    for status in ("inactive", "risk"):
        assert (await move(at_risk, status, coordinator)).status_code == 200
        assert (await client.get(path, headers=plain)).json() == before

    for status in ("inactive", "risk"):
        answers = [await move(volunteer, status, plain) for volunteer in (calm, at_risk)]
        assert [(a.status_code, a.json()["detail"]) for a in answers] == [
            (400, "error.volunteer.invalid_transition")
        ] * 2
    for volunteer in (calm, at_risk):
        assert (await move(volunteer, "leaved", plain, "Left after a risk")).status_code == 200
    assert await seen(calm) == await seen(at_risk)
    await at_risk.arefresh_from_db()
    assert at_risk.leaved_reason == "Left after a risk"


async def test_papers_open_for_their_readers_through_links_that_ask_again(
    client, charity, other_charity, owner_user, member, volunteer
):
    keeper = await sync_to_async(member)("keeper", "volunteers.view", "volunteers.manage_documents")
    viewer = await sync_to_async(member)("viewer", "volunteers.view")
    path = url(charity, f"/volunteers/{volunteer.id}")
    file = {"file": ("id.png", PNG, "image/png")}
    assert (await client.post(f"{path}/documents", files=file, headers=auth_headers(viewer))).status_code == 403
    page = {"file": ("id.pdf", b"<html><script>alert(1)</script></html>", "application/pdf")}
    bad = await client.post(f"{path}/documents", files=page, headers=auth_headers(keeper))
    assert (bad.status_code, bad.json()["detail"]) == (400, "error.volunteer.invalid_file_type")
    made = await client.post(f"{path}/documents", files=file, headers=auth_headers(keeper))
    assert made.status_code == 201, made.text
    opened = link(made.json()["documents"][0]["file_url"])
    assert (await client.get(opened)).status_code == 200

    shown = (await client.get(path, headers=auth_headers(viewer))).json()["documents"]
    assert len(shown) == 1 and shown[0]["file_url"] == ""
    document = await VolunteerDocument.objects.aget()
    foreign = await sync_to_async(lambda: other_charity.created_by)()
    for user in (viewer, foreign):
        minted = await sync_to_async(links.mint)("volunteer_doc", document.id, viewer=user.pk)
        assert (await client.get(link(minted))).status_code == 404
    await Membership.objects.filter(user=keeper).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(opened)).status_code == 404

    storage, name = document.file.storage, document.file.name
    assert storage.exists(name)
    gone = await client.delete(f"{path}/documents/{document.id}", headers=auth_headers(owner_user))
    assert gone.status_code == 200 and gone.json()["documents"] == [] and not storage.exists(name)


# ── status ──


async def test_the_status_moves_along_allowed_steps_and_is_logged(client, charity, owner_user, volunteer):
    path, headers = url(charity, f"/volunteers/{volunteer.id}"), auth_headers(owner_user)

    async def move(status, note=""):
        return await client.post(f"{path}/transition", json={"to_status": status, "note": note}, headers=headers)

    jump = await move("active")
    assert (jump.status_code, jump.json()["detail"]) == (400, "error.volunteer.invalid_transition")
    for status in ("under_review", "approved", "active"):
        assert (await move(status)).json()["status"] == status
    left = (await move("leaved", "Moved away")).json()
    assert left["leaved_reason"] == "Moved away" and left["leaved_at"]
    back = (await move("active")).json()
    assert back["leaved_reason"] == "" and back["leaved_at"] is None
    log = (await client.get(f"{path}/status-log", headers=headers)).json()
    assert {(e["from_status"], e["to_status"]) for e in log} == {
        ("applied", "under_review"), ("under_review", "approved"), ("approved", "active"), ("active", "leaved"),
        ("leaved", "active"),
    }  # fmt: skip


@pytest.mark.parametrize(
    ("kind", "days", "expected"),
    [
        ("continuous", 5, "active"), ("continuous", 45, "inactive"), ("continuous", 120, "risk"),
        ("seasonal", 45, "active"), ("seasonal", 120, "risk"), ("project_based", 5, "inactive"),
    ],
)  # fmt: skip
def test_the_status_follows_the_time_since_the_last_work(charity, kind, days, expected):
    volunteer = new_volunteer(charity, status="active", volunteer_type=kind)
    volunteer.last_activity_at = timezone.now() - timedelta(days=days)
    assert compute_status(volunteer) == expected


def test_decided_statuses_stay_and_activity_never_moves_back(charity):
    long_ago = timezone.now() - timedelta(days=400)
    for number, status in enumerate(("applied", "under_review", "rejected", "leaved")):
        volunteer = new_volunteer(charity, f"V-{number}", status=status, approved_at=long_ago)
        assert compute_status(volunteer) == status
    helper = new_volunteer(charity, "V-9", status="active", volunteer_type="event_based", approved_at=timezone.now())
    new_task(new_board(charity), to=[helper])
    assert compute_status(helper) == "active"  # an open task keeps someone who helps now and then
    latest = helper.last_activity_at = timezone.now()
    assert mark_task_activity(helper, when=long_ago).last_activity_at == latest


# ── age ──


async def test_nobody_under_18_becomes_a_volunteer(client, charity, owner_user, volunteer):
    headers, path = auth_headers(owner_user), url(charity, "/volunteers")
    tomorrow_18, today_18 = years_ago(18, days=1), years_ago(18)
    young = {**PERSON, "email": "young@example.org", "date_of_birth": tomorrow_18.isoformat()}
    for response in (
        await client.post(path, json=young, headers=headers),
        await client.patch(f"{path}/{volunteer.id}", json={"date_of_birth": tomorrow_18.isoformat()}, headers=headers),
    ):
        assert (response.status_code, response.json()["detail"]) == (400, UNDER_AGE)
    assert await Volunteer.objects.acount() == 1
    adult = await client.post(path, json={**young, "date_of_birth": today_18.isoformat()}, headers=headers)
    assert adult.status_code == 201
    age = (await client.get(f"{path}/{adult.json()['id']}/age", headers=headers)).json()
    assert age["age_status"] == "unverified"  # a stated date proves nothing


async def test_staff_verify_a_date_and_a_minor_found_out_is_never_approved(
    client, charity, other_charity, owner_user, member, volunteer
):
    verifier = await sync_to_async(member)("verifier", "volunteers.verify_dob")
    path = url(charity, f"/volunteers/{volunteer.id}")

    async def verify(birth: date):
        body = {"date_of_birth": birth.isoformat()}
        return await client.post(f"{path}/date-of-birth/verify", json=body, headers=auth_headers(verifier))

    impossible = await verify(timezone.localdate() + timedelta(days=1))
    assert (impossible.status_code, impossible.json()["detail"]) == (400, "error.volunteers.invalid_date_of_birth")
    adult = (await verify(date(1990, 1, 1))).json()
    assert adult["age_status"] == "adult" and adult["dob_verified_at"] and adult["dob_verified_by_name"]
    foreign = url(other_charity, f"/volunteers/{volunteer.id}/date-of-birth/verify")
    other_owner = await sync_to_async(lambda: other_charity.created_by)()
    refused = await client.post(foreign, json={"date_of_birth": "1990-01-01"}, headers=auth_headers(other_owner))
    assert refused.status_code == 404

    # The checked date shows they are not old enough: it is recorded, and the record cannot be approved.
    assert (await verify(years_ago(17))).json()["age_status"] == "minor"
    await Volunteer.objects.filter(id=volunteer.id).aupdate(status="under_review")
    for status in ("approved", "active"):
        response = await client.post(f"{path}/transition", json={"to_status": status}, headers=auth_headers(owner_user))
        assert (response.status_code, response.json()["detail"]) == (400, UNDER_AGE)
    ended = await client.post(f"{path}/transition", json={"to_status": "leaved"}, headers=auth_headers(owner_user))
    assert ended.status_code == 200
    cleared = await client.delete(f"{path}/date-of-birth/verify", headers=auth_headers(verifier))
    assert cleared.json()["age_status"] == "unverified"


async def test_an_edit_cannot_claim_a_verification(client, charity, owner_user, volunteer):
    path = url(charity, f"/volunteers/{volunteer.id}")
    body = {"date_of_birth": "1990-01-01", "dob_verified_at": "2026-01-01T00:00:00Z"}
    assert (await client.patch(path, json=body, headers=auth_headers(owner_user))).status_code == 422
    await volunteer.arefresh_from_db()
    assert volunteer.date_of_birth is None and volunteer.dob_verified_at is None


def test_another_date_drops_the_verification_whichever_way_it_is_saved(charity, owner_user, volunteer):
    minors.verify_date_of_birth(volunteer, date(1990, 5, 5), owner_user)

    def stored():
        return Volunteer.objects.get(id=volunteer.id)

    same = stored()
    same.first_name = "Renamed"
    same.save(update_fields=["first_name"])
    partial = Volunteer.objects.only("id", "status").get(id=volunteer.id)
    partial.status = "inactive"
    partial.save(update_fields=["status"])
    assert minors.age_status(stored()) == "adult"
    other = stored()
    other.date_of_birth = date(1980, 5, 5)
    other.save(update_fields=["date_of_birth"])
    assert minors.age_status(stored()) == "unverified" and stored().dob_verified_by_id is None


# ── roles and teams ──


async def test_volunteer_roles_and_teams_are_the_organizations_own(
    client, charity, other_charity, owner_user, volunteer
):
    headers, path = auth_headers(owner_user), url(charity, f"/volunteers/{volunteer.id}")

    def rows(organization):
        role = VolunteerRole.objects.create(charity=organization, name="Gardener", slug="gardener-x")
        return role, Team.objects.create(charity=organization, name="Garden", slug="garden-x")

    (role, team), (foreign_role, foreign_team) = [await sync_to_async(rows)(c) for c in (charity, other_charity)]
    for suffix, key, mine, foreign, shown in (
        ("possible-roles", "role_id", role, foreign_role, "possible_roles"),
        ("teams", "team_id", team, foreign_team, "teams"),
    ):
        refused = await client.post(f"{path}/{suffix}", json={key: str(foreign.id)}, headers=headers)
        assert refused.status_code == 404, refused.text
        added = await client.post(f"{path}/{suffix}", json={key: str(mine.id)}, headers=headers)
        assert added.status_code == 201 and len(added.json()[shown]) == 1, added.text
    system = await VolunteerRole.objects.acreate(charity=charity, name="Fixed", slug="fixed-x", is_system=True)
    kept = await client.delete(url(charity, f"/volunteer-roles/{system.id}"), headers=headers)
    assert (kept.status_code, kept.json()["detail"]) == (400, "error.volunteer_role.cannot_delete_system")
