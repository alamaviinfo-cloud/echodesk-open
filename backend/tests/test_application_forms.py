"""Public application forms: building one, the open link, what a submission makes, and the limits against abuse."""

import json
from datetime import date

import pytest
from asgiref.sync import sync_to_async
from django.core.cache import cache

from api.applications import security, uploads
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.autonotify.models import AutoNotifySend
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.files.models import CharityFile
from apps.history.models import ChangeLog
from apps.modules import gate
from apps.tasks.models import Notification
from apps.teams.models import Team
from apps.tenants.models import Charity
from apps.volunteers.models import Volunteer
from tests.application_helpers import FIELDS, PDF, STATUS, applied, apply, new_form, public_url
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.task_helpers import url

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _open_door(charity, monkeypatch):
    """The module is on, no counter is left from another test, and a form may be sent at once."""
    switch_modules(charity, applications=True, volunteers=True, beneficiaries=True)
    cache.clear()
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 0)
    yield
    cache.clear()


def said(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"].removeprefix("error.applications.")


# ── building ──


async def test_building_a_form_needs_the_edit_right_of_its_kind(client, charity, other_charity, make_user, owner_user):
    path = url(charity, "/application-forms")
    body = {kind: {"kind": kind, "title": "Form", "fields": FIELDS[kind]} for kind in FIELDS}
    assert (await client.get(path)).status_code == 401
    nobody = await sync_to_async(member_with)(charity, make_user, "nobody@example.org", "tasks.view")
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", "volunteers.view")
    editor = await sync_to_async(member_with)(
        charity, make_user, "editor@example.org", "volunteers.view", "volunteers.edit"
    )
    assert (await client.get(path, headers=auth_headers(nobody))).status_code == 403
    assert (await client.post(path, json=body["volunteer"], headers=auth_headers(reader))).status_code == 403
    assert (await client.post(path, json=body["beneficiary"], headers=auth_headers(editor))).status_code == 403
    made = await client.post(path, json=body["volunteer"], headers=auth_headers(editor))
    assert made.status_code == 201, made.text
    aid = await new_form(client, charity, owner_user, "beneficiary")
    listed = await client.get(path, headers=auth_headers(reader))
    assert [row["id"] for row in listed.json()] == [made.json()["id"]]
    assert (await client.get(f"{path}/{aid['id']}", headers=auth_headers(reader))).status_code == 403
    elsewhere = url(other_charity, "/application-forms")
    assert (await client.get(elsewhere, headers=auth_headers(owner_user))).status_code == 403


async def test_a_form_keeps_its_question_ids_and_an_old_link_stops_working(client, charity, owner_user):
    form, headers = await new_form(client, charity, owner_user), auth_headers(owner_user)
    path = url(charity, f"/application-forms/{form['id']}")
    email = next(field for field in form["fields"] if field["maps_to"] == "email")
    assert email["locked"] and email["required"] and email["field_type"] == "email"
    kept = [field for field in form["fields"] if field["maps_to"] != "city"]
    days = {"label": "Which days?", "field_type": "multi_select", "options": ["Saturday", "Sunday"]}
    changed = (await client.patch(path, json={"fields": [*kept, days]}, headers=headers)).json()
    assert [field["id"] for field in changed["fields"][:-1]] == [field["id"] for field in kept]
    assert changed["fields"][-1]["options"] == ["Saturday", "Sunday"]

    renewed = (await client.post(f"{path}/regenerate-token", headers=headers)).json()
    assert (await client.get(public_url(form))).status_code == 404
    assert (await client.get(public_url(renewed))).status_code == 200
    assert (await client.delete(path, headers=headers)).status_code == 204
    assert not await ApplicationForm.objects.aexists()


async def test_a_form_that_could_not_make_a_record_is_refused(client, charity, other_charity, owner_user):
    foreign = await Team.objects.acreate(charity=other_charity, name="Elsewhere")
    select = {"label": "Pick", "field_type": "select"}
    for body, expected in (
        ({"kind": "volunteer", "fields": FIELDS["volunteer"][:1]}, (400, "required_field_missing")),
        ({"kind": "volunteer", "fields": [*FIELDS["volunteer"], select]}, (400, "options_required")),
        ({"kind": "volunteer", "fields": [{"maps_to": "salary", "label": "Pay"}]}, (400, "unknown_standard_field")),
        ({"kind": "volunteer", "team_id": str(foreign.id)}, (404, "team_not_found")),
        ({"kind": "beneficiary", "team_id": str(foreign.id)}, (400, "volunteer_only_target")),
    ):
        answer = await client.post(
            url(charity, "/application-forms"), json={"title": "Form", **body}, headers=auth_headers(owner_user)
        )
        assert said(answer) == expected, body


# ── the open link ──


async def test_a_closed_form_answers_like_an_unknown_one(client, charity, owner_user):
    forms = {kind: await new_form(client, charity, owner_user, kind) for kind in FIELDS}
    page = (await client.get(public_url(forms["volunteer"]))).json()
    assert page["charity_name"] == charity.name and page["ticket"]
    assert not {"id", "public_token", "notify_user_ids", "counts"} & set(page)

    async def is_open(kind) -> bool:
        read, sent = await client.get(public_url(forms[kind])), await apply_blindly(kind)
        if read.status_code == 200:
            return True
        assert said(read) == said(sent) == (404, "form_not_found")
        return False

    async def apply_blindly(kind):
        cache.clear()
        return await client.post(public_url(forms[kind], "/submit"), data={"payload": "{}"})

    # The kind's own module, then the applications module.
    await sync_to_async(switch_modules)(charity, applications=True, volunteers=False)
    assert not await is_open("volunteer") and await is_open("beneficiary")
    await sync_to_async(switch_modules)(charity, applications=False, volunteers=True)
    assert not await is_open("volunteer") and not await is_open("beneficiary")
    await sync_to_async(switch_modules)(charity, applications=True, volunteers=True)
    assert await is_open("volunteer")
    await ApplicationForm.objects.filter(id=forms["volunteer"]["id"]).aupdate(is_active=False)
    assert not await is_open("volunteer") and await is_open("beneficiary")
    await Charity.objects.filter(id=charity.id).aupdate(is_active=False)
    await sync_to_async(gate.invalidate)(charity.id)
    assert not await is_open("beneficiary")


# ── what a submission makes ──


async def test_a_volunteer_application_makes_an_applied_volunteer(client, charity, owner_user):
    form = await new_form(client, charity, owner_user)
    application = await applied(client, form, files={"CV": ("cv.pdf", PDF, "application/pdf")})
    volunteer = await Volunteer.objects.aget(charity=charity)
    assert (volunteer.status, volunteer.email, volunteer.city) == ("applied", "helper@example.org", "Sampletown")
    assert volunteer.agreed_data_privacy_at and volunteer.consent_channel == "online_form"
    assert volunteer.date_of_birth == date(1990, 4, 12) and volunteer.dob_verified_at is None
    assert sorted([skill.name async for skill in volunteer.skills.all()]) == ["Cooking", "Driving"]
    assert (application.status, application.created_record) == ("new", True)
    assert application.volunteer_id == volunteer.id and application.consent_text
    assert len(application.ip_hash) == 64  # a keyed hash, not the address
    cv = await CharityFile.objects.aget(volunteer=volunteer)
    assert (cv.mime_type, cv.is_sensitive) == ("application/pdf", False)
    note = await Notification.objects.aget(recipient=owner_user, type="volunteer_application")
    assert (note.payload["name"], note.payload["duplicate"]) == ("Helper Example", False)
    entry = await ChangeLog.objects.aget(model_label="volunteers.Volunteer", action="create")
    assert (entry.source, entry.label, entry.actor_id) == ("system", "application_form", None)


async def test_a_request_for_help_keeps_private_answers_in_one_place(client, charity, owner_user):
    form = await new_form(client, charity, owner_user, "beneficiary")
    application = await applied(client, form, files={"Report": ("report.pdf", PDF, "application/pdf")})
    person = await Beneficiary.objects.select_related("household").aget(charity=charity)
    assert (person.status, person.source, person.is_head) == ("registered", "self", True)
    assert person.national_id_number == "TEST-0001" and person.consent_data_at
    assert (person.household.family_size, person.household.city) == (5, "Sampletown")
    # What went onto the record is not kept a second time on the application.
    answers = {a["maps_to"] or a["label"]: a for a in application.answers}
    for key in ("national_id_number", "phone"):
        assert answers[key]["value"] is None and answers[key]["on_record"], key
    assert answers["Tell us more"]["value"] == "Private story"
    assert (await CharityFile.objects.aget(beneficiary=person)).is_sensitive
    # No name in the notification, no answers in the history.
    note = await Notification.objects.aget(recipient=owner_user, type="beneficiary_application")
    assert note.payload["name"] == "" and "Mary" not in str(note.payload)
    changes = [e.changes async for e in ChangeLog.objects.filter(model_label="applications.ApplicationSubmission")]
    assert changes and "Private story" not in str(changes) and "TEST-0001" not in str(changes)


async def test_nobody_under_18_applies_as_a_volunteer(client, charity, owner_user):
    form = await new_form(client, charity, owner_user)
    refused = await apply(client, form, date_of_birth=f"{date.today().year - 10}-01-01")
    field = next(f["id"] for f in form["fields"] if f["maps_to"] == "date_of_birth")
    assert refused.status_code == 400
    assert refused.json() == {"detail": "error.volunteers.under_minimum_age", "field_id": field}
    assert not await Volunteer.objects.aexists() and not await ApplicationSubmission.objects.aexists()


async def test_someone_already_known_gets_the_same_answer_and_no_second_record(client, charity, owner_user):
    form = await new_form(client, charity, owner_user)
    first = await apply(client, form)
    again = await apply(client, form, email="HELPER@example.org")
    assert again.status_code == first.status_code == 201
    assert {**first.json(), "reference_code": ""} == {**again.json(), "reference_code": ""}
    by_phone = await applied(client, form, email="other@example.org", phone="0555 000 00 01")
    assert (by_phone.status, by_phone.duplicate_reason, by_phone.created_record) == ("duplicate", "phone", False)
    assert await Volunteer.objects.acount() == 1

    aid = await new_form(client, charity, owner_user, "beneficiary")
    await applied(client, aid)
    same = await applied(
        client, aid, first_name="MARY", last_name="example", phone="0555 000 00 09", national_id_number=""
    )
    assert (same.status, same.duplicate_reason) == ("duplicate", "name_birth_date")
    assert await Beneficiary.objects.acount() == 1 and await BeneficiaryHousehold.objects.acount() == 1


async def test_the_reference_code_goes_to_a_new_applicants_address_within_limits(
    client, charity, other_charity, owner_user, make_user, monkeypatch
):
    clock = [1_800_000_001.0]
    monkeypatch.setattr("api.ratelimit.time.time", lambda: clock[0])
    form = await new_form(client, charity, owner_user)

    async def receipts() -> int:
        return await AutoNotifySend.objects.filter(rule_key="applications.received").acount()

    async def forget_the_person() -> None:
        await ApplicationSubmission.objects.all().adelete()
        await Volunteer.objects.all().adelete()

    await applied(client, form)
    assert await receipts() == 1
    clock[0] += 3600
    await applied(client, form)  # matched someone known: nobody is told a code by e-mail
    assert await receipts() == 1
    # The address is whatever was typed, so one mailbox gets one mail in 10 minutes…
    await forget_the_person()
    for expected in (2, 2):
        await applied(client, form)
        assert await receipts() == expected
        await forget_the_person()
    # …and five in 30 days.
    for expected in (3, 4, 5, 5):
        clock[0] += 3600
        await applied(client, form)
        assert await receipts() == expected
        await forget_the_person()


# ── against abuse ──


async def test_bots_missing_consent_and_wrong_answers_store_nothing(client, charity, owner_user, monkeypatch):
    form, other = await new_form(client, charity, owner_user), await new_form(client, charity, owner_user)
    ids = {field["maps_to"]: field["id"] for field in form["fields"]}
    # The honeypot answers like a success.
    trapped = await apply(client, form, payload={"website": "https://spam.example"})
    assert trapped.status_code == 201 and trapped.json()["reference_code"]
    cache.clear()
    assert said(await apply(client, form, payload={"consent": False})) == (400, "consent_required")
    missing = await apply(client, form, email="")
    assert said(missing) == (400, "answer_required") and missing.json()["field_id"] == ids["email"]
    wrong = await apply(client, form, phone="abc")
    assert said(wrong) == (400, "invalid_answer") and wrong.json()["field_id"] == ids["phone"]
    cache.clear()
    for ticket in ("forged", (await client.get(public_url(other))).json()["ticket"]):
        assert said(await apply(client, form, payload={"ticket": ticket})) == (400, "invalid_ticket")
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 30)
    assert said(await apply(client, form)) == (400, "too_fast")
    assert not await ApplicationSubmission.objects.aexists() and not await Volunteer.objects.aexists()


async def test_one_address_sends_a_form_five_times_in_ten_minutes(client, charity, owner_user, monkeypatch):
    monkeypatch.setattr("api.ratelimit.time.time", lambda: 1_800_000_001.0)
    form, other = await new_form(client, charity, owner_user), await new_form(client, charity, owner_user)
    statuses = [(await apply(client, form, payload={"website": "x"})).status_code for _ in range(6)]
    assert statuses == [201] * 5 + [429]
    assert (await apply(client, other, payload={"website": "x"})).status_code == 201


async def test_documents_are_judged_by_their_bytes_and_size(client, charity, owner_user, monkeypatch):
    form = await new_form(client, charity, owner_user)
    fake = await apply(client, form, files={"CV": ("cv.pdf", b"only text", "application/pdf")})
    assert said(fake) == (400, "file_type")
    monkeypatch.setattr(uploads, "MAX_FILE_BYTES", 10)
    large = await apply(client, form, files={"CV": ("cv.pdf", PDF, "application/pdf")})
    assert said(large) == (400, "file_too_large")
    # A file for a question that takes none.
    page = (await client.get(public_url(form))).json()
    city = next(field["id"] for field in page["fields"] if field["maps_to"] == "city")
    sent = await client.post(
        public_url(form, "/submit"),
        data={"payload": json.dumps({"answers": {}, "consent": True, "ticket": page["ticket"]})},
        files=[(f"file_{city}", ("a.pdf", PDF, "application/pdf"))],
    )
    assert said(sent) == (400, "invalid_answer")
    assert not await CharityFile.objects.aexists() and not await Volunteer.objects.aexists()


# ── the status page ──


async def test_the_status_needs_the_code_and_the_contact_and_names_nobody(client, charity, owner_user, monkeypatch):
    monkeypatch.setattr("api.ratelimit.time.time", lambda: 1_800_000_001.0)
    application = await applied(client, await new_form(client, charity, owner_user, "beneficiary"))
    code, phone = application.reference_code, "0555 000 00 02"

    async def ask(**body):
        return await client.post(STATUS, json=body)

    right = await ask(code=code.lower().replace("-", ""), phone=phone)
    assert right.status_code == 200, right.text
    assert right.json()["status"] == "received"
    assert set(right.json()) == {"status", "charity_name", "charity_logo_url", "submitted_on"}
    # A wrong contact and an unknown code look the same.
    wrong_contact = await ask(code=code, phone="0555 000 00 03")
    wrong_code = await ask(code="AAAA-AAAA", phone=phone)
    by_mail = await ask(code=code, email="nobody@example.org")
    assert wrong_contact.json() == wrong_code.json() == by_mail.json() == {
        "detail": "error.applications.status_not_found"
    }  # fmt: skip
    assert {r.status_code for r in (wrong_contact, wrong_code, by_mail)} == {404}
    assert said(await ask(code=code)) == (400, "contact_required")
    # Five tries for one code, the right contact included.
    assert [(await ask(code=code, phone=phone)).status_code for _ in range(3)] == [200, 200, 429]
