"""A second person recorded with a hidden child's ID number. The person typing gets the answer of an unknown number;
the child's file gets one open `duplicate_record` task, which only the child programme's team can read. By hand, from a
changed record, from an import and from an application."""

import json
import uuid

import pytest
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone

from api.applications import security
from apps.applications.models import ApplicationForm, ApplicationFormField
from apps.beneficiaries.models import Beneficiary, BeneficiaryFeedback
from apps.history.models import ChangeLog
from apps.orphans.duplicates import NOTE_LENGTH, report_second_records
from apps.orphans.models import OrphanFile, OrphanIdentity, OrphanTask
from apps.surveys.models import Survey, SurveyResponse, SurveyVersion
from tests.child_files import modules_on, new_household, staff_with
from tests.child_files import url as orphans_url
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

NUMBER = "TEST-0001"
UNKNOWN = "TEST-0009"
REGISTER = (
    "beneficiaries.view", "beneficiaries.view_sensitive", "beneficiaries.create", "beneficiaries.edit",
    "beneficiaries.import", "tasks.view", "tasks.manage",
)  # fmt: skip
# Answers of two records differ by these only.
OWN_FIELDS = ("id", "code", "national_id_number", "created_at", "updated_at")


def _url(charity, path: str) -> str:
    return f"/api/v1/charities/{charity.id}{path}"


@pytest.fixture
def worker(charity, make_user):
    return staff_with(charity, make_user, "worker@example.org", *REGISTER, "history.view_all", unlocked=False)


@pytest.fixture
def seer(charity, make_user):
    return staff_with(charity, make_user, "seer@example.org", *REGISTER, "orphans.program", "orphans.edit")


@pytest.fixture
def child_file(charity):
    modules_on(charity)
    household = new_household(charity)
    sara = Beneficiary.objects.create(
        charity=charity, household=household, code="B-1", first_name="Sara", national_id_number=NUMBER
    )
    return OrphanFile.objects.create(charity=charity, child=sara, household=household, file_number="CF-000001")


async def _create(client, charity, user, number: str, **extra):
    body = {"first_name": "Second", "national_id_number": number, **extra}
    return await client.post(_url(charity, "/beneficiaries"), json=body, headers=auth_headers(user))


async def _created(client, charity, user, number: str) -> dict:
    response = await _create(client, charity, user, number)
    assert response.status_code == 201, response.text
    return response.json()


def _shape(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in OWN_FIELDS}


async def _open_tasks(child_file) -> list[OrphanTask]:
    return [task async for task in OrphanTask.objects.filter(orphan=child_file, status="open")]


@pytest.mark.parametrize("typed", [NUMBER, "TEST 0001", "test-00-01", " TEST0001 "])
async def test_adding_a_person_answers_as_for_an_unknown_number(client, charity, child_file, worker, typed):
    second = await _created(client, charity, worker, typed)
    other = await _created(client, charity, worker, UNKNOWN)
    assert _shape(second) == _shape(other)
    [task] = await _open_tasks(child_file)
    assert (task.kind, task.note) == ("duplicate_record", second["code"])
    assert task.due_on is not None


async def test_changing_a_number_answers_as_for_an_unknown_number(client, charity, child_file, worker):
    record = await _created(client, charity, worker, "")
    answers = []
    for number in (UNKNOWN, "TEST 0001"):
        response = await client.patch(
            _url(charity, f"/beneficiaries/{record['id']}"),
            json={"national_id_number": number},
            headers=auth_headers(worker),
        )
        answers.append((response.status_code, _shape(response.json())))
        assert len(await _open_tasks(child_file)) == (0 if number == UNKNOWN else 1)
    assert answers[0] == answers[1] and answers[0][0] == 200


async def test_only_a_changed_number_opens_the_task_again(client, charity, child_file, worker):
    record = await _created(client, charity, worker, NUMBER)
    await OrphanTask.objects.filter(orphan=child_file).aupdate(status="done")
    path = _url(charity, f"/beneficiaries/{record['id']}")
    for body in ({"community": "North"}, {"national_id_number": "TEST 0001"}, {"national_id_number": UNKNOWN}):
        assert (await client.patch(path, json=body, headers=auth_headers(worker))).status_code == 200
        assert await _open_tasks(child_file) == [], body
    again = await client.patch(path, json={"national_id_number": NUMBER}, headers=auth_headers(worker))
    assert again.status_code == 200 and len(await _open_tasks(child_file)) == 1


async def test_a_number_held_only_by_the_file_counts_too(client, charity, child_file, worker):
    """The child's record has no number; the sealed identity of the file does."""
    await Beneficiary.objects.filter(id=child_file.child_id).aupdate(national_id_number="")
    await OrphanIdentity.objects.acreate(orphan=child_file, id_number="TEST0001")
    second = await _created(client, charity, worker, "TEST-0001")
    [task] = await _open_tasks(child_file)
    assert task.note == second["code"]


async def test_an_import_reports_and_a_second_one_adds_its_code(client, charity, child_file, worker):
    async def commit(*numbers):
        rows = [{"first_name": "Second", "national_id_number": number} for number in numbers]
        response = await client.post(
            _url(charity, "/beneficiaries/import/commit"), json={"rows": rows}, headers=auth_headers(worker)
        )
        assert response.status_code == 200, response.text
        return response.json()

    first = await commit(NUMBER, UNKNOWN)
    assert first == {"households_created": 0, "beneficiaries_created": 2}
    [task] = await _open_tasks(child_file)
    await commit("test 0001")
    [same] = await _open_tasks(child_file)
    codes = [
        code
        async for code in Beneficiary.objects.filter(charity=charity, first_name="Second")
        .exclude(national_id_number=UNKNOWN)
        .order_by("created_at")
        .values_list("code", flat=True)
    ]
    assert same.id == task.id and same.note == ", ".join(codes) and len(codes) == 2


async def test_no_task_when_the_person_typing_sees_the_child(client, charity, child_file, seer):
    second = await _created(client, charity, seer, NUMBER)
    record = await client.get(_url(charity, f"/beneficiaries/{second['id']}"), headers=auth_headers(seer))
    assert record.json()["possible_duplicate_ids"] == [str(child_file.child_id)]
    assert await _open_tasks(child_file) == []


async def test_the_child_itself_and_another_organization_are_not_second_records(
    client, charity, other_charity, child_file, worker, make_user
):
    @sync_to_async
    def report_the_child():
        with transaction.atomic():
            report_second_records(charity, [child_file.child])

    await report_the_child()
    await sync_to_async(modules_on)(other_charity)
    outsider = await sync_to_async(staff_with)(
        other_charity, make_user, "elsewhere@example.org", *REGISTER, unlocked=False
    )
    await _created(client, other_charity, outsider, NUMBER)
    assert await _open_tasks(child_file) == []


async def test_a_long_list_of_codes_is_cut_between_two_codes(charity, child_file):
    people = [Beneficiary(charity=charity, code=f"B-LONG-{n:04d}", national_id_number=NUMBER) for n in range(400)]

    @sync_to_async
    def report():
        with transaction.atomic():
            report_second_records(charity, people)

    await report()
    [task] = await _open_tasks(child_file)
    codes = task.note.split(", ")
    assert len(task.note) <= NOTE_LENGTH and codes == [f"B-LONG-{n:04d}" for n in range(len(codes))]


async def test_the_task_is_read_only_through_the_child_file(client, charity, child_file, worker, seer):
    second = await _created(client, charity, worker, NUMBER)
    listed = await client.get(orphans_url(charity, "/tasks"), headers=auth_headers(seer))
    assert [(row["kind"], row["note"]) for row in listed.json()] == [("duplicate_record", second["code"])]
    own = await client.get(orphans_url(charity, f"/{child_file.id}/tasks"), headers=auth_headers(seer))
    assert own.status_code == 200 and second["code"] in own.text
    # The person who caused it: no route of the section, and no trace anywhere else.
    for path in ("/tasks", f"/{child_file.id}/tasks"):
        assert (await client.get(orphans_url(charity, path), headers=auth_headers(worker))).status_code == 403
    for path in ("/my-tasks", "/my-tasks/counts", "/notifications", "/history", "/task-boards"):
        seen = await client.get(_url(charity, path), headers=auth_headers(worker))
        assert seen.status_code == 200, (path, seen.text)
        assert "duplicate_record" not in seen.text and "CF-000001" not in seen.text, path
        assert str(child_file.id) not in seen.text and str(child_file.child_id) not in seen.text, path
    mine = await client.get(_url(charity, "/history"), params={"mine": "true"}, headers=auth_headers(worker))
    assert second["code"] in mine.text and "rphan" not in mine.text


# ── applications ──


@pytest.fixture
def form(charity, child_file):
    made = ApplicationForm.objects.create(
        charity=charity, kind="beneficiary", title="Ask for help", consent_text="I agree."
    )
    for order, (key, kind) in enumerate(
        (("first_name", "text"), ("last_name", "text"), ("phone", "phone"), ("national_id_number", "text"),
         ("date_of_birth", "date"))
    ):  # fmt: skip
        ApplicationFormField.objects.create(form=made, maps_to=key, label=key, field_type=kind, sort_order=order)
    return made


async def _apply(client, form, monkeypatch, **answers) -> str:
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 0)
    page = (await client.get(f"/api/v1/public/forms/{form.public_token}")).json()
    keyed = {field["id"]: answers[field["maps_to"]] for field in page["fields"] if field["maps_to"] in answers}
    payload = {"answers": keyed, "consent": True, "ticket": page["ticket"]}
    sent = await client.post(f"/api/v1/public/forms/{form.public_token}/submit", data={"payload": json.dumps(payload)})
    assert sent.status_code == 201, sent.text
    return sent.json()["reference_code"]


async def _applications(client, charity, user) -> dict[str, dict]:
    listed = await client.get(_url(charity, "/applications"), headers=auth_headers(user))
    assert listed.status_code == 200, listed.text
    return {row["reference_code"]: row for row in listed.json()["results"]}


async def test_an_application_with_the_childs_number_is_a_new_person(
    client, charity, child_file, form, worker, monkeypatch
):
    person = {"first_name": "Second", "last_name": "Person"}
    codes = [
        await _apply(client, form, monkeypatch, **person, phone=f"+90 555 000 00 0{n}", national_id_number=number)
        for n, number in enumerate((NUMBER, UNKNOWN))
    ]
    rows = await _applications(client, charity, worker)
    hidden, unknown = (rows[code] for code in codes)
    for name in ("status", "created_record", "duplicate_reason"):
        assert hidden[name] == unknown[name], name
    assert (hidden["status"], hidden["created_record"]) == ("new", True)
    assert hidden["record"]["id"] != str(child_file.child_id)
    accepted = [
        await client.post(_url(charity, f"/applications/{row['id']}/accept"), json={}, headers=auth_headers(worker))
        for row in (hidden, unknown)
    ]
    assert [a.status_code for a in accepted] == [200, 200]
    assert accepted[0].json()["status"] == accepted[1].json()["status"]
    [task] = await _open_tasks(child_file)
    assert task.note == hidden["record"]["code"]


async def test_the_childs_phone_name_and_birth_date_match_no_application(
    client, charity, child_file, form, worker, monkeypatch
):
    await Beneficiary.objects.filter(id=child_file.child_id).aupdate(
        last_name="Example", date_of_birth="2016-03-14", phone="+90 555 000 00 07"
    )
    code = await _apply(
        client, form, monkeypatch, first_name="Sara", last_name="Example", phone="+90 555 000 00 07",
        date_of_birth="2016-03-14",
    )  # fmt: skip
    row = (await _applications(client, charity, worker))[code]
    assert (row["status"], row["duplicate_reason"], row["created_record"]) == ("new", "", True)
    # Someone known who has no child file still matches.
    again = await _apply(client, form, monkeypatch, first_name="Sara", last_name="Example", phone="+90 555 000 00 07")
    assert (await _applications(client, charity, worker))[again]["duplicate_reason"] == "phone"


async def test_merging_the_childs_number_into_a_record_tells_the_childs_file(
    client, charity, child_file, form, worker, monkeypatch
):
    await _apply(client, form, monkeypatch, first_name="Mary", last_name="Person", phone="+90 555 000 00 08")
    code = await _apply(
        client, form, monkeypatch, first_name="Mary", last_name="Person", phone="+90 555 000 00 08",
        national_id_number=NUMBER,
    )  # fmt: skip
    row = (await _applications(client, charity, worker))[code]
    assert row["duplicate_reason"] == "phone" and await _open_tasks(child_file) == []
    merged = await client.post(_url(charity, f"/applications/{row['id']}/merge"), json={}, headers=auth_headers(worker))
    assert merged.status_code == 200, merged.text
    [task] = await _open_tasks(child_file)
    assert task.note == row["record"]["code"]


async def test_an_applicant_who_got_a_child_file_is_no_longer_shown(
    client, charity, child_file, form, worker, monkeypatch
):
    code = await _apply(client, form, monkeypatch, first_name="Adam", last_name="Person", phone="+90 555 000 00 06")
    row = (await _applications(client, charity, worker))[code]
    assert row["contact_phone"] == "+90 555 000 00 06"
    person = await Beneficiary.objects.aget(id=row["record"]["id"])
    await Beneficiary.objects.filter(id=person.id).aupdate(phone="+90 555 000 00 05")
    await OrphanFile.objects.acreate(
        charity=charity, child=person, household_id=person.household_id, file_number="CF-000002"
    )
    row = (await _applications(client, charity, worker))[code]
    # The household's own phone stays: it is on the household card as well.
    assert row["record"] is None and row["contact_phone"] == "+90 555 000 00 06"


# ── surveys and history ──


async def test_a_survey_answer_is_not_linked_to_the_child(client, charity, child_file, worker, make_user):
    manager = await sync_to_async(staff_with)(
        charity, make_user, "surveys@example.org", "surveys.view", "surveys.manage", "beneficiaries.view",
        unlocked=False,
    )  # fmt: skip
    survey = await Survey.objects.acreate(charity=charity, title={"en": "Visit"}, languages=["en"], field_enabled=True)
    version = await SurveyVersion.objects.acreate(survey=survey, number=1, definition={"sections": []})
    answer = await SurveyResponse.objects.acreate(
        charity=charity, survey=survey, version=version, channel="field", submitted_at=timezone.now()
    )
    path = _url(charity, f"/surveys/{survey.id}/responses/{answer.id}")
    replies = [
        await client.patch(path, json={"beneficiary_id": str(pk)}, headers=auth_headers(manager))
        for pk in (child_file.child_id, uuid.uuid4())
    ]
    assert replies[0].status_code == 400
    assert (replies[0].status_code, replies[0].text) == (replies[1].status_code, replies[1].text)
    # Linked before the child got a file: the link is left out of the answer and the filter finds nothing.
    await SurveyResponse.objects.filter(id=answer.id).aupdate(beneficiary_id=child_file.child_id)
    seen = await client.get(path, headers=auth_headers(manager))
    assert seen.status_code == 200 and str(child_file.child_id) not in seen.text
    listed = await client.get(
        _url(charity, "/survey-responses"), params={"beneficiary_id": str(child_file.child_id)},
        headers=auth_headers(manager),
    )  # fmt: skip
    assert listed.status_code == 200 and listed.json() == {"items": [], "total": 0}


async def test_the_history_has_no_row_about_the_child(client, charity, child_file, worker, make_user):
    """Not of the record, the notes, or a complaint, also after it is deleted."""
    seer = await sync_to_async(staff_with)(
        charity, make_user, "historian@example.org", "history.view_all", "beneficiaries.view", "orphans.program"
    )
    grown = await Beneficiary.objects.acreate(charity=charity, code="B-2", first_name="Grown")
    _, deleted, grown_feedback = [
        await BeneficiaryFeedback.objects.acreate(charity=charity, beneficiary_id=pk, message="Text")
        for pk in (child_file.child_id, child_file.child_id, grown.id)
    ]
    await deleted.adelete()
    path = _url(charity, "/history")
    seen = await client.get(path, headers=auth_headers(worker))
    about = {row["object_id"] for row in seen.json()["results"]}
    logged = {
        object_id
        async for object_id in ChangeLog.objects.filter(
            charity=charity, model_label="beneficiaries.BeneficiaryFeedback"
        ).values_list("object_id", flat=True)
    }
    assert len(logged) == 3 and logged & about == {str(grown_feedback.id)}
    assert str(child_file.child_id) not in about
    everything = await client.get(path, headers=auth_headers(seer))
    assert logged <= {row["object_id"] for row in everything.json()["results"]}
