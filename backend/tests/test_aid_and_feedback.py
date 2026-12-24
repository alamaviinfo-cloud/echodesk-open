"""Aid records with their signatures and signed lists, the aid report, and what people tell the organization."""

import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async

from apps.beneficiaries.models import Beneficiary, BeneficiaryFeedback, BeneficiaryHousehold, Distribution
from apps.currencies.models import Currency
from apps.files.models import CharityFile
from apps.tenants.models import Membership
from tests.child_files import modules_on, staff_with
from tests.conftest import auth_headers
from tests.people import role_of, set_permissions, switch_modules
from tests.upload_fixtures import png

pytestmark = pytest.mark.django_db(transaction=True)

VIEW = "beneficiaries.view"


@pytest.fixture
def send(client):
    async def call(method: str, charity, user, path: str, body=None, **kwargs):
        headers = auth_headers(user) if user else {}
        return await client.request(
            method, f"/api/v1/charities/{charity.id}{path}", json=body, headers=headers, **kwargs
        )

    return call


@pytest.fixture
def worker(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "worker@example.org", VIEW, "beneficiaries.distribute", unlocked=False)


@pytest.fixture
def handler(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "handler@example.org", VIEW, "beneficiaries.feedback", unlocked=False)


@pytest.fixture
def reader(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "reader@example.org", VIEW, unlocked=False)


def _records(charity, tag: str) -> dict:
    home = BeneficiaryHousehold.objects.create(charity=charity, code=f"H-{tag}", head_name=tag)
    one = Beneficiary.objects.create(
        charity=charity, household=home, code=f"B-{tag}", first_name=tag, date_of_birth=date(1985, 1, 1)
    )
    owner = Membership.objects.get(charity=charity, is_owner=True)
    return {
        "beneficiary_id": str(one.id), "household_id": str(home.id), "distributed_by_id": str(owner.id),
        "assigned_to_id": str(owner.id),
    }  # fmt: skip


@pytest.fixture
def own(charity):
    return _records(charity, "own")


@pytest.fixture
def foreign(other_charity):
    return _records(other_charity, "foreign")


def _image():
    return {"file": ("signature.png", png(), "image/png")}


# ── aid records ──


async def test_aid_is_recorded_changed_and_deleted_each_with_its_permission(
    send, charity, worker, reader, owner_user, own
):
    body = {"beneficiary_id": own["beneficiary_id"], "aid_type": "food_parcel", "quantity": 2}
    assert (await send("POST", charity, None, "/distributions", body)).status_code == 401
    assert (await send("POST", charity, reader, "/distributions", body)).status_code == 403
    made = await send("POST", charity, worker, "/distributions", body)
    assert (made.status_code, made.json()["beneficiary_name"], made.json()["quantity"]) == (201, "own", 2)
    path = f"/distributions/{made.json()['id']}"
    changes = {"household_id": own["household_id"], "distributed_by_id": own["distributed_by_id"]}
    assert (await send("PATCH", charity, reader, path, changes)).status_code == 403
    changed = (await send("PATCH", charity, worker, path, changes)).json()
    assert (changed["household_code"], changed["distributed_by_name"]) == ("H-own", owner_user.full_name)
    assert (await send("GET", charity, reader, "/distributions")).json()["count"] == 1
    assert (await send("DELETE", charity, worker, path)).status_code == 403
    assert (await send("DELETE", charity, owner_user, path)).status_code == 204


@pytest.mark.parametrize("field", ["beneficiary_id", "household_id", "distributed_by_id"])
async def test_aid_never_links_to_another_organization(send, charity, worker, own, foreign, field):
    body = {"beneficiary_id": own["beneficiary_id"], field: foreign[field]}
    assert (await send("POST", charity, worker, "/distributions", body)).status_code == 404
    aid = await Distribution.objects.acreate(charity=charity, beneficiary_id=own["beneficiary_id"])
    changed = await send("PATCH", charity, worker, f"/distributions/{aid.id}", {field: foreign[field]})
    assert changed.status_code == 404
    await aid.arefresh_from_db()
    assert str(getattr(aid, field)) != foreign[field]
    assert await Distribution.objects.filter(charity=charity).acount() == 1


async def test_a_signature_opens_only_for_who_may_read_the_aid(client, send, charity, worker, reader, own):
    aid = await Distribution.objects.acreate(charity=charity, beneficiary_id=own["beneficiary_id"])
    path = f"/distributions/{aid.id}/signature"
    assert (await send("POST", charity, reader, path, files=_image())).status_code == 403
    signed = await send("POST", charity, worker, path, files=_image())
    assert signed.status_code == 200 and signed.json()["signed_at"]
    [row] = (await send("GET", charity, reader, "/distributions")).json()["results"]
    assert (await client.get(row["signature_url"], headers=auth_headers(reader))).status_code == 200
    # The link asks again at every opening.
    role = await sync_to_async(role_of)(reader, charity)
    await sync_to_async(set_permissions)(role, "members.view")
    assert (await client.get(row["signature_url"], headers=auth_headers(reader))).status_code == 404


async def test_a_signed_list_is_a_sensitive_file_and_never_shows_a_child(send, charity, worker, reader, own):
    adult = await Distribution.objects.acreate(charity=charity, beneficiary_id=own["beneficiary_id"])
    path = f"/distributions/{adult.id}/signed-list"
    assert (await send("POST", charity, reader, path, files=_image())).status_code == 403
    stored = await send("POST", charity, worker, path, files=_image())
    assert stored.status_code == 201
    kept = await CharityFile.objects.aget(id=stored.json()["file_id"])
    assert kept.is_sensitive and str(kept.beneficiary_id) == own["beneficiary_id"]
    child = await Beneficiary.objects.acreate(
        charity=charity, code="B-9", first_name="Sara", date_of_birth=date(date.today().year - 9, 1, 1)
    )
    minor = await Beneficiary.objects.acreate(
        charity=charity, code="B-8", first_name="Adam", vulnerability="unaccompanied_minor"
    )
    refused = [
        await Distribution.objects.acreate(charity=charity, beneficiary=child),
        await Distribution.objects.acreate(charity=charity, beneficiary=minor),
        await Distribution.objects.acreate(
            charity=charity, beneficiary_id=own["beneficiary_id"], status=Distribution.Status.CANCELLED
        ),
    ]
    for aid in refused:
        answer = await send("POST", charity, worker, f"/distributions/{aid.id}/signed-list", files=_image())
        assert (answer.status_code, answer.json()["detail"]) == (409, "error.beneficiaries.signed_list_not_allowed")
    unknown = await send("POST", charity, worker, f"/distributions/{uuid.uuid4()}/signed-list", files=_image())
    assert unknown.status_code == 404


async def test_the_aid_report_never_adds_two_currencies(send, charity, other_charity, reader):
    def seed():
        first, _ = Currency.objects.get_or_create(code="EUR", charity=None, defaults={"name": "Euro"})
        second, _ = Currency.objects.get_or_create(code="USD", charity=None, defaults={"name": "US Dollar"})
        for value, currency in ((1500, first), (300, first), (100, second), (None, None)):
            Distribution.objects.create(charity=charity, value=value, currency=currency)
        Distribution.objects.create(charity=other_charity, value=9999, currency=first)

    await sync_to_async(seed)()
    report = (await send("GET", charity, reader, "/beneficiary-reach-report")).json()
    assert report["total_distributions"] == 4
    assert {row["currency_code"]: row["total"] for row in report["value_by_currency"]} == {"EUR": 1800, "USD": 100}


# ── feedback ──


async def test_the_complainant_is_shown_only_to_who_handles_feedback(send, charity, handler, reader):
    base = {"charity": charity, "contact_name": "Mary Example", "contact_phone": "+90 555 000 00 01"}
    await BeneficiaryFeedback.objects.acreate(**base, subject="Treatment", message="Shouted at", is_sensitive=True)
    await BeneficiaryFeedback.objects.acreate(**base, subject="Queue", message="Too long")
    rows = (await send("GET", charity, reader, "/feedback")).json()["results"]
    assert {row["subject"]: row["message"] for row in rows} == {"": "", "Queue": "Too long"}
    assert all(row["contact_name"] == row["contact_phone"] == "" and row["sensitive_hidden"] for row in rows)
    full = (await send("GET", charity, handler, "/feedback")).json()["results"]
    assert {row["message"] for row in full} == {"Shouted at", "Too long"}
    assert all(row["contact_phone"] == base["contact_phone"] for row in full)


@pytest.fixture
def editor(charity, make_user):
    """Edits records, but neither handles feedback nor sees sensitive fields."""
    modules_on(charity)
    return staff_with(charity, make_user, "editor@example.org", VIEW, "beneficiaries.edit", unlocked=False)


@pytest.fixture
def remover(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "remover@example.org", VIEW, "beneficiaries.delete", unlocked=False)


async def test_a_sensitive_complaint_stays_closed_to_an_editor(send, charity, handler, editor, remover, own):
    secret = {
        "subject": "About a worker", "message": "What happened", "category": "conduct", "resolution": "Moved away",
        "contact_name": "Caller", "contact_phone": "+90 555 000 00 09",
    }  # fmt: skip
    complaint = await BeneficiaryFeedback.objects.acreate(
        charity=charity, is_sensitive=True, beneficiary_id=own["beneficiary_id"], household_id=own["household_id"],
        **secret,
    )  # fmt: skip
    path = f"/feedback/{complaint.id}"
    # Neither an empty change nor taking the mark off opens it.
    for body in ({}, {"is_sensitive": False}, {"resolution": "x"}):
        refused = await send("PATCH", charity, editor, path, body)
        assert refused.status_code == 403 and not any(value in refused.text for value in secret.values())
    [row] = (await send("GET", charity, editor, "/feedback")).json()["results"]
    assert {row[field] for field in secret} == {""} and row["sensitive_hidden"]
    assert (row["beneficiary_id"], row["household_id"], row["household_code"]) == (None, None, "")
    # Asking for one person's feedback does not say that a sensitive complaint is about them.
    about = f"/feedback?beneficiary_id={own['beneficiary_id']}"
    assert (await send("GET", charity, editor, about)).json()["count"] == 0
    assert (await send("GET", charity, handler, about)).json()["count"] == 1
    assert (await send("PATCH", charity, handler, path, {"is_sensitive": False})).json()["message"] == "What happened"
    # Deleting asks the same question.
    await BeneficiaryFeedback.objects.filter(id=complaint.id).aupdate(is_sensitive=True)
    assert (await send("DELETE", charity, remover, path)).status_code == 403
    assert await BeneficiaryFeedback.objects.filter(id=complaint.id).aexists()
    await BeneficiaryFeedback.objects.filter(id=complaint.id).aupdate(is_sensitive=False)
    # An ordinary one can be edited; who said it stays hidden.
    changed = (await send("PATCH", charity, editor, path, {"status": "in_review"})).json()
    assert (changed["status"], changed["contact_phone"], changed["contact_name"]) == ("in_review", "", "")
    assert (await send("DELETE", charity, remover, path)).status_code == 204


async def test_feedback_is_recorded_assigned_and_resolved(send, charity, handler, reader, own):
    body = {"type": "complaint", "message": "A parcel was short", "satisfaction": 2,
            "beneficiary_id": own["beneficiary_id"], "household_id": own["household_id"]}  # fmt: skip
    assert (await send("POST", charity, reader, "/feedback", body)).status_code == 403
    made = (await send("POST", charity, handler, "/feedback", body)).json()
    assert (made["beneficiary_name"], made["household_code"], made["status"]) == ("own", "H-own", "new")
    path = f"/feedback/{made['id']}"
    change = {"assigned_to_id": own["assigned_to_id"], "status": "resolved", "resolution": "A new parcel was given"}
    assert (await send("PATCH", charity, reader, path, change)).status_code == 403
    done = (await send("PATCH", charity, handler, path, change)).json()
    assert done["resolved_at"] and done["assigned_to_id"] == own["assigned_to_id"]
    counts = (await send("GET", charity, handler, "/feedback-counts")).json()
    assert (counts["total"], counts["open"], counts["resolved"]) == (1, 0, 1)
    assert (await send("DELETE", charity, reader, path)).status_code == 403


@pytest.mark.parametrize("field", ["beneficiary_id", "household_id", "assigned_to_id"])
async def test_feedback_never_links_to_another_organization(send, charity, handler, foreign, field):
    body = {"message": "Text", field: foreign[field]}
    assert (await send("POST", charity, handler, "/feedback", body)).status_code == 404
    assert not await BeneficiaryFeedback.objects.filter(charity=charity).aexists()


async def test_the_public_form_takes_feedback_only_where_the_module_is_on(client, charity, other_charity):
    await sync_to_async(modules_on)(charity)
    form = await client.get(f"/api/v1/public/charities/{charity.id}/feedback-form")
    assert form.status_code == 200 and set(form.json()) >= {"charity_name"}
    body = {"charity_id": str(charity.id), "type": "complaint", "message": "The queue was long"}
    # Fields the form does not have are not taken: nobody outside links a record or sets a status.
    extra = {"status": "closed", "beneficiary_id": str(uuid.uuid4())}
    assert (await client.post("/api/v1/public/beneficiary-feedback", json={**body, **extra})).status_code == 201
    assert (await client.post("/api/v1/public/beneficiary-feedback", json=body)).status_code == 201
    for row in [f async for f in BeneficiaryFeedback.objects.filter(charity=charity)]:
        assert (row.status, row.beneficiary_id, row.source) == ("new", None, "public")
    empty = await client.post("/api/v1/public/beneficiary-feedback", json={**body, "message": ""})
    assert empty.status_code == 422
    await sync_to_async(switch_modules)(other_charity, beneficiaries=False)
    assert (await client.get(f"/api/v1/public/charities/{other_charity.id}/feedback-form")).status_code == 404
    closed = {**body, "charity_id": str(other_charity.id)}
    assert (await client.post("/api/v1/public/beneficiary-feedback", json=closed)).status_code == 404
