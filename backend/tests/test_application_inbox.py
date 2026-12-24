"""The applications inbox: who reads what, accepting, merging, rejecting and erasing."""

import csv
import io
from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from api.applications import security
from apps.applications.models import ApplicationSubmission
from apps.autonotify.models import AutoNotifySend
from apps.beneficiaries.models import Beneficiary
from apps.files.models import CharityFile
from apps.history.models import ChangeLog
from apps.teams.models import Team, VolunteerTeamMembership
from apps.volunteers.models import Volunteer, VolunteerStatusLog
from tests.application_helpers import FIELDS, PDF, STATUS, applied, apply, decide, new_form
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.task_helpers import url

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _open_door(charity, other_charity, monkeypatch):
    for organization in (charity, other_charity):
        switch_modules(organization, applications=True, volunteers=True, beneficiaries=True)
    cache.clear()
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 0)
    yield
    cache.clear()


@pytest.fixture
def member(charity, make_user):
    """A member with exactly the given permissions."""
    return sync_to_async(lambda name, *codenames: member_with(charity, make_user, f"{name}@example.org", *codenames))


async def both(client, charity, user) -> dict[str, ApplicationSubmission]:
    return {kind: await applied(client, await new_form(client, charity, user, kind)) for kind in FIELDS}


async def read(client, charity, user, application) -> dict:
    answer = await client.get(url(charity, f"/applications/{application.id}"), headers=auth_headers(user))
    assert answer.status_code == 200, answer.text
    return answer.json()


# ── who reads what ──


async def test_each_kind_opens_with_its_own_rights(client, charity, other_charity, owner_user, member):
    applications = await both(client, charity, owner_user)
    prefix = {"volunteer": "volunteers", "beneficiary": "beneficiaries"}
    for kind, other in (("volunteer", "beneficiary"), ("beneficiary", "volunteer")):
        reader = await member(f"reader-{kind}", f"{prefix[kind]}.view")
        # Every right on the other kind opens nothing here.
        stranger = await member(
            f"stranger-{kind}", *(f"{prefix[other]}.{right}" for right in ("view", "edit", "delete"))
        )
        listed = await client.get(url(charity, "/applications"), headers=auth_headers(reader))
        assert [row["id"] for row in listed.json()["results"]] == [str(applications[kind].id)]
        counts = (await client.get(url(charity, "/applications/counts"), headers=auth_headers(reader))).json()
        assert counts[kind]["new"] == 1 and counts[other] is None
        one = url(charity, f"/applications/{applications[kind].id}")
        assert (await client.get(one, headers=auth_headers(reader))).status_code == 200
        assert (await client.get(one, headers=auth_headers(stranger))).status_code == 403
        for user in (reader, stranger):
            for action in ("accept", "merge", "reject"):
                assert (await decide(client, charity, user, applications[kind], action)).status_code == 403, action
            assert (await client.delete(one, headers=auth_headers(user))).status_code == 403
    outsider = await member("outsider", "tasks.view")
    assert (await client.get(url(charity, "/applications"), headers=auth_headers(outsider))).status_code == 403
    # Another organization's address does not reach these applications.
    foreign_owner = await other_charity.memberships.select_related("user").aget(is_owner=True)
    path = url(other_charity, f"/applications/{applications['volunteer'].id}")
    assert (await client.get(path, headers=auth_headers(foreign_owner.user))).status_code == 404


async def test_a_kind_whose_module_is_off_is_closed(client, charity, owner_user):
    applications = await both(client, charity, owner_user)
    headers = auth_headers(owner_user)
    await sync_to_async(switch_modules)(charity, applications=True, volunteers=False)
    listed = (await client.get(url(charity, "/applications"), headers=headers)).json()
    assert [row["id"] for row in listed["results"]] == [str(applications["beneficiary"].id)]
    one = await client.get(url(charity, f"/applications/{applications['volunteer'].id}"), headers=headers)
    assert (one.status_code, one.json()["detail"]) == (403, "error.platform.module_disabled")
    await sync_to_async(switch_modules)(charity, applications=False, volunteers=True)
    assert (await client.get(url(charity, "/applications"), headers=headers)).status_code == 403


async def test_private_answers_are_hidden_without_the_sensitive_right(client, charity, owner_user, member):
    form = await new_form(client, charity, owner_user, "beneficiary")
    application = await applied(client, form, files={"Report": ("report.pdf", PDF, "application/pdf")})
    reader = await member("reader", "beneficiaries.view")
    path = url(charity, f"/applications/{application.id}")
    shown = await client.get(path, headers=auth_headers(reader))
    for private in ("TEST-0001", "Private story", "555 000 00 02", "report.pdf"):
        assert private not in shown.text, private
    body = shown.json()
    assert body["applicant_name"] == "Mary Example" and body["contact_hidden"] is True
    assert body["files"][0]["hidden"] and body["files"][0]["download_url"] == ""
    hidden = {a["maps_to"] or a["label"] for a in body["answers"] if a["hidden"]}
    assert {"national_id_number", "phone", "Tell us more"} <= hidden and "city" not in hidden

    full = await read(client, charity, owner_user, application)
    answers = {a["maps_to"] or a["label"]: a for a in full["answers"]}
    # Read from the person's record, where it lives.
    assert answers["national_id_number"]["value"] == "TEST-0001" and answers["national_id_number"]["on_record"]
    assert full["contact_phone"] == "+90 555 000 00 02" and full["files"][0]["download_url"]


async def test_a_birth_date_and_the_risk_status_follow_the_volunteer_record(client, charity, owner_user, member):
    application = await applied(client, await new_form(client, charity, owner_user))
    await Volunteer.objects.filter(id=application.volunteer_id).aupdate(status="risk")
    reader = await member("reader", "volunteers.view")
    verifier = await member("verifier", "volunteers.view", "volunteers.verify_dob", "volunteers.view_risk")

    def birth(body) -> str | None:
        return next(a["value"] for a in body["answers"] if a["maps_to"] == "date_of_birth")

    plain, checked = (
        await read(client, charity, reader, application),
        await read(client, charity, verifier, application),
    )
    assert (birth(plain), plain["record"]["status"]) == (None, "inactive")
    assert (birth(checked), checked["record"]["status"]) == ("1990-04-12", "risk")
    # The age filter would tell the same thing.
    by_age = url(charity, "/applications?kind=volunteer&age_min=18")
    assert (await client.get(by_age, headers=auth_headers(reader))).status_code == 403
    found = await client.get(by_age, headers=auth_headers(verifier))
    assert found.status_code == 200 and found.json()["count"] == 1


async def test_the_list_is_exported_with_its_right_and_without_formulas(client, charity, owner_user, member):
    await applied(client, await new_form(client, charity, owner_user), city="=1+1")
    path = url(charity, "/applications/export.csv?kind=volunteer")
    reader = await member("reader", "volunteers.view", "volunteers.view_sensitive")
    exporter = await member("exporter", "volunteers.view", "volunteers.export")
    assert (await client.get(path, headers=auth_headers(reader))).status_code == 403
    sent = await client.get(path, headers=auth_headers(exporter))
    assert sent.status_code == 200
    [_, row] = csv.reader(io.StringIO(sent.content.decode("utf-8-sig")))
    assert "'=1+1" in row and "helper@example.org" in row and "1990-04-12" not in row
    aid = await client.get(url(charity, "/applications/export.csv?kind=beneficiary"), headers=auth_headers(owner_user))
    assert aid.status_code == 400


# ── accepting ──


async def test_accepting_a_volunteer_approves_them_into_the_forms_team(client, charity, owner_user):
    team = await Team.objects.acreate(charity=charity, name="Kitchen")
    application = await applied(client, await new_form(client, charity, owner_user, team_id=str(team.id)))
    done = await decide(client, charity, owner_user, application, "accept", "We met")
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "accepted" and done.json()["reviewed_by_name"]
    volunteer = await Volunteer.objects.aget(id=application.volunteer_id)
    assert volunteer.status == "approved" and volunteer.approved_at
    logs = VolunteerStatusLog.objects.filter(volunteer=volunteer).order_by("changed_at")
    assert [(log.from_status, log.to_status) async for log in logs] == [
        ("applied", "under_review"), ("under_review", "approved"),
    ]  # fmt: skip
    assert await VolunteerTeamMembership.objects.filter(volunteer=volunteer, team=team).aexists()
    assert await AutoNotifySend.objects.filter(rule_key="applications.welcome").acount() == 1
    again = await decide(client, charity, owner_user, application, "reject")
    assert (again.status_code, again.json()["detail"]) == (409, "error.applications.already_reviewed")


async def test_accepting_a_request_for_help_verifies_the_person_and_the_household(client, charity, owner_user, member):
    application = await applied(client, await new_form(client, charity, owner_user, "beneficiary"))
    editor = await member("editor", "beneficiaries.view", "beneficiaries.edit")
    assert (await decide(client, charity, editor, application, "accept")).status_code == 200
    person = await Beneficiary.objects.select_related("household").aget(id=application.beneficiary_id)
    assert (person.status, person.household.status) == ("verified", "verified")


async def test_an_application_of_someone_known_is_merged_into_blank_fields_only(client, charity, owner_user):
    known = await Volunteer.objects.acreate(
        charity=charity, code="V-T-1", first_name="Helper", last_name="Known", email="helper@example.org"
    )
    application = await applied(client, await new_form(client, charity, owner_user))
    assert (application.status, application.volunteer_id) == ("duplicate", known.id)
    refused = await decide(client, charity, owner_user, application, "accept")
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.applications.wrong_action")
    assert (await decide(client, charity, owner_user, application, "merge")).json()["status"] == "accepted"
    await known.arefresh_from_db()
    assert (known.last_name, known.city, known.phone) == ("Known", "Sampletown", "+90 555 000 00 01")
    assert known.status == "applied"  # the record's status is left to staff


# ── rejecting and erasing ──


async def test_rejecting_a_volunteer_erases_what_only_the_decision_needed(client, charity, owner_user):
    application = await applied(client, await new_form(client, charity, owner_user))
    assert (await decide(client, charity, owner_user, application, "reject", "No place")).status_code == 200
    volunteer = await Volunteer.objects.aget(id=application.volunteer_id)
    assert (volunteer.status, volunteer.date_of_birth, volunteer.gender) == ("rejected", None, "")
    await application.arefresh_from_db()
    assert "1990-04-12" not in str(application.answers)
    logged = [(e.changes, e.snapshot) async for e in ChangeLog.objects.filter(charity=charity)]
    assert logged and "1990-04-12" not in str(logged)
    assert not await AutoNotifySend.objects.filter(rule_key="applications.welcome").aexists()


async def test_rejecting_a_request_for_help_closes_the_record_it_made(client, charity, owner_user):
    form = await new_form(client, charity, owner_user, "beneficiary")
    application = await applied(client, form)
    assert (await decide(client, charity, owner_user, application, "reject", "Too far away")).status_code == 200
    person = await Beneficiary.objects.select_related("household").aget(id=application.beneficiary_id)
    assert (person.status, person.leaved_reason, person.household.status) == ("archived", "Too far away", "inactive")
    await application.arefresh_from_db()
    assert "Private story" not in str(application.answers)
    # The applicant learns that it is closed, never why.
    asked = await client.post(STATUS, json={"code": application.reference_code, "phone": "05550000002"})
    assert asked.json()["status"] == "closed" and "Too far" not in asked.text


async def test_the_reason_of_a_rejected_request_for_help_is_as_closed_as_on_the_record(
    client, charity, owner_user, member
):
    """It becomes the person's leaving reason, which only `beneficiaries.view_sensitive` opens."""
    application = await applied(client, await new_form(client, charity, owner_user, "beneficiary"))
    assert (await decide(client, charity, owner_user, application, "reject", "Too far away")).status_code == 200
    viewer = await member("viewer", "beneficiaries.view")
    assert (await read(client, charity, viewer, application))["review_note"] == ""
    trusted = await member("trusted", "beneficiaries.view", "beneficiaries.view_sensitive")
    assert (await read(client, charity, trusted, application))["review_note"] == "Too far away"
    logged = [(e.changes, e.snapshot) async for e in ChangeLog.objects.filter(charity=charity)]
    assert logged and "Too far away" not in str(logged)


async def test_rejecting_leaves_a_record_that_was_there_before(client, charity, owner_user):
    form = await new_form(client, charity, owner_user)
    first = await applied(client, form)
    second = await applied(client, form)
    assert (await decide(client, charity, owner_user, second, "reject")).status_code == 200
    volunteer = await Volunteer.objects.aget(id=first.volunteer_id)
    assert volunteer.status == "applied" and volunteer.date_of_birth


async def test_deleting_an_application_keeps_the_record(client, charity, owner_user, member):
    application = await applied(client, await new_form(client, charity, owner_user))
    path = url(charity, f"/applications/{application.id}")
    editor = await member("editor", "volunteers.view", "volunteers.edit")
    remover = await member("remover", "volunteers.view", "volunteers.delete")
    assert (await client.delete(path, headers=auth_headers(editor))).status_code == 403
    assert (await client.delete(path, headers=auth_headers(remover))).status_code == 204
    assert not await ApplicationSubmission.objects.aexists() and await Volunteer.objects.acount() == 1


async def test_old_rejected_applications_go_with_their_documents(client, charity, owner_user):
    form = await new_form(client, charity, owner_user)
    cv = {"CV": ("cv.pdf", PDF, "application/pdf")}
    old = await applied(client, form, files=cv)
    recent = await applied(client, form, files=cv, email="second@example.org", phone="+90 555 000 00 03")
    open_one = await applied(client, form, files=cv, email="third@example.org", phone="+90 555 000 00 04")
    for application in (old, recent):
        assert (await decide(client, charity, owner_user, application, "reject")).status_code == 200
    rows = ApplicationSubmission.objects.filter(id__in=[old.id, open_one.id])
    await rows.aupdate(reviewed_at=timezone.now() - timedelta(days=400))
    await sync_to_async(call_command)("purge_applications", verbosity=0)
    assert {a.id async for a in ApplicationSubmission.objects.all()} == {recent.id, open_one.id}
    assert await CharityFile.objects.acount() == 2


# ── asking for documents ──


async def test_documents_are_asked_for_while_the_application_is_open(client, charity, owner_user, member):
    applications = await both(client, charity, owner_user)
    reader = await member("reader", "volunteers.view")

    async def ask(user, kind="volunteer", text="A copy of the certificate"):
        path = url(charity, f"/applications/{applications[kind].id}/missing-documents")
        return await client.put(path, json={"text": text}, headers=auth_headers(user))

    assert (await ask(reader)).status_code == 403
    assert (await ask(owner_user, "beneficiary")).status_code == 400
    for _ in range(2):  # the same request again is no second e-mail
        assert (await ask(owner_user)).json()["missing_documents"] == "A copy of the certificate"
    assert await AutoNotifySend.objects.filter(rule_key="applications.documents_requested").acount() == 1
    assert (await decide(client, charity, owner_user, applications["volunteer"], "reject")).status_code == 200
    assert (await ask(owner_user)).status_code == 409


async def test_a_form_with_its_own_reviewers_tells_only_them(client, charity, other_charity, owner_user, member):
    from apps.tasks.models import Notification

    chosen, editor = await member("chosen", "volunteers.view"), await member("editor", "volunteers.edit")
    form = await new_form(client, charity, owner_user, notify_user_ids=[str(chosen.id)])
    await applied(client, form)
    told = Notification.objects.filter(type="volunteer_application")
    assert [n.recipient_id async for n in told] == [chosen.id]
    await told.adelete()
    everyone = await new_form(client, charity, owner_user)
    assert (await apply(client, everyone, email="new@example.org", phone="+90 555 000 00 05")).status_code == 201
    assert {n.recipient_id async for n in told.all()} == {owner_user.id, editor.id}
    foreign = await other_charity.memberships.aget(is_owner=True)
    body = {"kind": "volunteer", "title": "Form", "notify_user_ids": [str(foreign.user_id)]}
    refused = await client.post(url(charity, "/application-forms"), json=body, headers=auth_headers(owner_user))
    assert refused.status_code == 404
