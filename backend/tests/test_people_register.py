"""Households and people: records, status, notes, import, export, the field lookup, and what stays masked for someone
without `beneficiaries.view_sensitive`."""

import csv
import io
import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async
from openpyxl import load_workbook

from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold, Distribution
from apps.history.models import ChangeLog
from tests.child_files import modules_on, staff_with
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

VIEW = "beneficiaries.view"
SENSITIVE = "beneficiaries.view_sensitive"
EDIT = ("beneficiaries.create", "beneficiaries.edit")
NUMBER = "TEST-0001"


@pytest.fixture
def send(client):
    async def call(method: str, charity, user, path: str, body=None, **kwargs):
        headers = auth_headers(user) if user else {}
        return await client.request(
            method, f"/api/v1/charities/{charity.id}{path}", json=body, headers=headers, **kwargs
        )

    return call


@pytest.fixture
def editor(charity, make_user):
    """Edits records without ever seeing their sensitive fields."""
    modules_on(charity)
    return staff_with(
        charity, make_user, "editor@example.org", VIEW, *EDIT, "beneficiaries.change_status", unlocked=False
    )


@pytest.fixture
def officer(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "officer@example.org", VIEW, SENSITIVE, *EDIT, unlocked=False)


@pytest.fixture
def reader(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "reader@example.org", VIEW, unlocked=False)


@pytest.fixture
def household(charity):
    return BeneficiaryHousehold.objects.create(
        charity=charity, code="H-1", head_name="John Example", phone="+90 555 000 00 01", address="1 Example Street",
        income_level="low", notes="Household note",
    )  # fmt: skip


@pytest.fixture
def person(charity, household):
    return Beneficiary.objects.create(
        charity=charity, household=household, code="B-1", first_name="Mary", last_name="Example",
        date_of_birth=date(1985, 1, 1), national_id_number=NUMBER, phone="+90 555 000 00 02",
        vulnerability="chronic", disability_type="hearing", notes="Personal note",
    )  # fmt: skip


def _in(charity, tag: str) -> dict:
    """A household and a person of another organization, as ids."""
    home = BeneficiaryHousehold.objects.create(charity=charity, code=f"H-{tag}", head_name=tag)
    one = Beneficiary.objects.create(charity=charity, household=home, code=f"B-{tag}", first_name=tag)
    return {"household_id": str(home.id), "beneficiary_id": str(one.id)}


# ── access ──


async def test_every_route_needs_its_own_permission(send, charity, reader, person, household, make_user):
    nobody = await sync_to_async(staff_with)(charity, make_user, "nobody@example.org", "members.view", unlocked=False)
    reads = ["/beneficiaries", "/beneficiaries/lookup", f"/beneficiaries/{person.id}", "/households",
             f"/households/{household.id}", "/beneficiary-counts", "/beneficiary-reach-report",
             f"/beneficiaries/{person.id}/status-log"]  # fmt: skip
    for path in reads:
        assert (await send("GET", charity, None, path)).status_code == 401, path
        assert (await send("GET", charity, nobody, path)).status_code == 403, path
        assert (await send("GET", charity, reader, path)).status_code == 200, path
    one = f"/beneficiaries/{person.id}"
    writes = [
        ("POST", "/beneficiaries", {"first_name": "New"}),
        ("PATCH", one, {"community": "North"}),
        ("DELETE", one, None),
        ("POST", f"{one}/transition", {"to_status": "verified"}),
        ("POST", f"{one}/notes", {"note": "Text"}),
        ("POST", "/households", {"head_name": "New"}),
        ("PATCH", f"/households/{household.id}", {"city": "Newtown"}),
        ("DELETE", f"/households/{household.id}", None),
        ("POST", "/beneficiaries/import/commit", {"rows": [{"first_name": "New"}]}),
        ("GET", "/beneficiaries/export.csv", None),
        ("GET", "/beneficiaries/export.xlsx", None),
    ]
    for method, path, body in writes:
        assert (await send(method, charity, reader, path, body)).status_code == 403, (method, path)
    assert await Beneficiary.objects.filter(charity=charity).acount() == 1


async def test_records_of_another_organization_are_out_of_reach(send, charity, other_charity, officer, person):
    await sync_to_async(modules_on)(other_charity)
    theirs = await sync_to_async(_in)(other_charity, "theirs")
    assert (await send("GET", other_charity, officer, "/beneficiaries")).status_code == 403
    for path in (f"/beneficiaries/{theirs['beneficiary_id']}", f"/households/{theirs['household_id']}"):
        assert (await send("GET", charity, officer, path)).status_code == 404
        assert (await send("PATCH", charity, officer, path, {"community": "x"})).status_code == 404
    linked = {"first_name": "New", "household_id": theirs["household_id"]}
    assert (await send("POST", charity, officer, "/beneficiaries", linked)).status_code == 404
    moved = await send(
        "PATCH", charity, officer, f"/beneficiaries/{person.id}", {"household_id": theirs["household_id"]}
    )
    assert (moved.status_code, moved.json()["detail"]) == (404, "error.beneficiaries.not_found")
    listed = (await send("GET", charity, officer, "/beneficiaries")).json()
    assert [row["id"] for row in listed["results"]] == [str(person.id)]


# ── records ──


async def test_a_household_and_its_member_from_start_to_archive(send, charity, officer):
    home = (await send("POST", charity, officer, "/households", {"head_name": "Mary Example"})).json()
    body = {"first_name": "Mary", "household_id": home["id"], "consent_data": True, "date_of_birth": "1985-01-01"}
    made = (await send("POST", charity, officer, "/beneficiaries", body)).json()
    assert made["code"] and made["status"] == "registered" and made["consent_data_at"]
    detail = (await send("GET", charity, officer, f"/households/{home['id']}")).json()
    assert (detail["member_count"], [m["id"] for m in detail["members"]]) == (1, [made["id"]])

    path = f"/beneficiaries/{made['id']}"
    for status in ("verified", "served", "inactive"):
        moved = await send("POST", charity, officer, f"{path}/transition", {"to_status": status})
        assert (moved.status_code, moved.json()["status"]) == (200, status)
    gone = (
        await send("POST", charity, officer, f"{path}/transition", {"to_status": "archived", "note": "Moved away"})
    ).json()
    assert gone["leaved_reason"] == "Moved away" and gone["leaved_at"]
    for archived, count in ((True, 1), (False, 0)):
        page = await send("GET", charity, officer, "/beneficiaries", params={"archived": archived})
        assert page.json()["count"] == count
    back = (await send("POST", charity, officer, f"{path}/transition", {"to_status": "registered"})).json()
    assert (back["status"], back["leaved_reason"], back["leaved_at"]) == ("registered", "", None)
    log = (await send("GET", charity, officer, f"{path}/status-log")).json()
    assert len(log) == 5 and log[-1]["from_status"] == "registered"


async def test_an_impossible_status_step_is_refused(send, charity, officer, person):
    path = f"/beneficiaries/{person.id}/transition"
    assert (await send("POST", charity, officer, path, {"to_status": "served"})).status_code == 200
    back = await send("POST", charity, officer, path, {"to_status": "registered"})
    assert (back.status_code, back.json()["detail"]) == (400, "error.beneficiaries.invalid_transition")


async def test_the_status_permission_alone_changes_only_the_status(send, charity, make_user, person):
    clerk = await sync_to_async(staff_with)(
        charity, make_user, "clerk@example.org", VIEW, "beneficiaries.change_status", unlocked=False
    )
    path = f"/beneficiaries/{person.id}"
    assert (await send("POST", charity, clerk, f"{path}/transition", {"to_status": "verified"})).status_code == 200
    assert (await send("PATCH", charity, clerk, path, {"community": "North"})).status_code == 403


async def test_the_reason_of_a_status_step_is_hidden_like_the_notes(send, charity, editor, officer, person):
    step = {"to_status": "inactive", "note": "Free text about the family"}
    path = f"/beneficiaries/{person.id}"
    moved = await send("POST", charity, editor, f"{path}/transition", step)
    assert moved.status_code == 200, moved.text
    for user, sees in ((editor, False), (officer, True)):
        log = await send("GET", charity, user, f"{path}/status-log")
        assert (step["note"] in log.text) is sees and log.json()[0]["to_status"] == "inactive"
        assert (await send("GET", charity, user, path)).json()["leaved_reason"] in (
            ("", step["note"]) if sees else ("",)
        )


async def test_an_edit_writes_only_what_was_sent_and_is_kept_in_the_history(send, charity, officer, person):
    second = await BeneficiaryHousehold.objects.acreate(charity=charity, code="H-2", head_name="Other Example")
    old = str(person.household_id)
    # Someone else changed the community in the meantime: an edit of the household leaves it.
    await Beneficiary.objects.filter(pk=person.pk).aupdate(community="South")
    path = f"/beneficiaries/{person.id}"
    assert (await send("PATCH", charity, officer, path, {"household_id": str(second.id)})).status_code == 200
    await person.arefresh_from_db()
    assert (person.household_id, person.community) == (second.id, "South")
    row = await ChangeLog.objects.filter(
        model_label="beneficiaries.Beneficiary", object_id=str(person.pk), action="update"
    ).alatest("created_at")
    assert (row.changes["household"]["old"], row.changes["household"]["new"]) == (old, str(second.id))


async def test_a_note_is_deleted_only_by_its_author(send, charity, officer, editor, person, owner_user):
    path = f"/beneficiaries/{person.id}/notes"
    note = (await send("POST", charity, officer, path, {"note": "Home visit"})).json()
    for other in (editor, owner_user):
        refused = await send("DELETE", charity, other, f"{path}/{note['id']}")
        assert (refused.status_code, refused.json()["detail"]) == (403, "error.beneficiaries.note_not_author")
    assert [row["id"] for row in (await send("GET", charity, officer, path)).json()] == [note["id"]]
    assert (await send("DELETE", charity, officer, f"{path}/{note['id']}")).status_code == 204


# ── sensitive fields ──


async def test_sensitive_fields_are_blank_without_the_permission(
    send, charity, reader, editor, officer, person, household
):
    one, home = f"/beneficiaries/{person.id}", f"/households/{household.id}"
    hidden = ("national_id_number", "phone", "vulnerability", "disability_type", "notes")
    answers = [
        (await send("GET", charity, reader, one)).json(),
        (await send("GET", charity, reader, "/beneficiaries")).json()["results"][0],
        (await send("GET", charity, reader, home)).json()["members"][0],
        (await send("PATCH", charity, editor, one, {"community": "North"})).json(),
        (await send("POST", charity, editor, f"{one}/transition", {"to_status": "verified"})).json(),
    ]
    for row in answers:
        assert row["full_name"] == "Mary Example" and row["sensitive_hidden"] is True
        assert [row[field] for field in hidden] == [""] * len(hidden)
    for shown in (
        (await send("GET", charity, reader, home)).json(),
        (await send("PATCH", charity, editor, home, {"city": "Newtown"})).json(),
    ):
        assert [shown[f] for f in ("phone", "email", "address", "income_level", "notes")] == [""] * 5
        assert shown["sensitive_hidden"] is True
    notes = await send("GET", charity, reader, f"{one}/notes")
    assert (notes.status_code, notes.json()["detail"]) == (403, "error.beneficiaries.sensitive_forbidden")
    whole = (await send("GET", charity, officer, one)).json()
    assert whole["phone"] == person.phone and whole["sensitive_hidden"] is False


async def test_a_hidden_value_can_be_neither_searched_nor_filtered(send, charity, reader, officer, person):
    async def count(user, path: str, **params) -> int:
        return (await send("GET", charity, user, path, params=params)).json()["count"]

    for path in ("/beneficiaries", "/beneficiaries/lookup"):
        for term in (NUMBER, "555 000 00 02"):
            assert await count(reader, path, q=term) == 0, (path, term)
            assert await count(officer, path, q=term) == 1, (path, term)
        assert await count(reader, path, q="Mary") == 1
    assert (await count(reader, "/households", q="555 000"), await count(officer, "/households", q="555 000")) == (0, 1)
    # The filter is ignored rather than telling who is ill.
    assert await count(reader, "/beneficiaries", vulnerability="orphan") == 1
    assert await count(officer, "/beneficiaries", vulnerability="orphan") == 0


async def test_a_hidden_value_cannot_be_overwritten_blindly(send, charity, editor, officer, person, household):
    one, home = f"/beneficiaries/{person.id}", f"/households/{household.id}"
    refusals = [
        (one, {"phone": "+90 555 000 00 09"}),
        (one, {"national_id_number": ""}),
        (one, {"community": "North", "notes": "x"}),
        (home, {"address": ""}),
        (home, {"income_level": "high"}),
        # The refusal reads only the body: it says nothing about whether the record exists.
        (f"/beneficiaries/{uuid.uuid4()}", {"phone": "+90 555 000 00 09"}),
    ]
    for path, body in refusals:
        refused = await send("PATCH", charity, editor, path, body)
        assert refused.status_code == 403, (path, body)
        assert refused.json()["detail"] == "error.beneficiaries.sensitive_write_forbidden"
    fresh = await Beneficiary.objects.aget(pk=person.pk)
    assert (fresh.phone, fresh.national_id_number, fresh.notes, fresh.community) == (
        person.phone, NUMBER, "Personal note", "",
    )  # fmt: skip
    # A new record may carry what its author typed.
    new = {"first_name": "New", "phone": "+90 555 000 00 03"}
    assert (await send("POST", charity, editor, "/beneficiaries", new)).status_code == 201
    assert (await send("PATCH", charity, officer, one, {"phone": "+90 555 000 00 09"})).status_code == 200


# ── import, export, lookup ──


async def test_an_import_counts_known_numbers_without_naming_anyone(send, charity, editor, person):
    rows = "first name,last name,national id\nOther,Name,TEST-0001\nNew,Name,TEST-0003\n,Nobody,\n"
    files = {"file": ("people.csv", rows.encode(), "text/csv")}
    answer = await send("POST", charity, editor, "/beneficiaries/import/preview", files=files)
    body = answer.json()
    assert (body["total"], body["duplicate_count"], body["error_count"]) == (3, 1, 1)
    assert [row["duplicate"] for row in body["rows"]] == [True, False, False]
    for known in ("Mary", person.code, str(person.id)):
        assert known not in answer.text


async def test_a_commit_checks_every_row_again(send, charity, editor):
    rows = [
        {"first_name": "Mary", "gender": "female", "household_code": "X", "household_head": "Mary Example"},
        {"first_name": "Adam", "household_code": "X"},
        {"first_name": "John", "gender": "not-a-gender"},
        {"first_name": "", "last_name": "Nameless"},
    ]
    done = await send("POST", charity, editor, "/beneficiaries/import/commit", {"rows": rows})
    assert (done.status_code, done.json()) == (200, {"households_created": 1, "beneficiaries_created": 2})
    homes = {b.household_id async for b in Beneficiary.objects.filter(charity=charity)}
    assert len(homes) == 1


async def test_an_export_holds_only_this_organization(send, charity, other_charity, owner_user, person):
    await sync_to_async(modules_on)(charity)
    await sync_to_async(_in)(other_charity, "theirs")
    for kind in ("csv", "xlsx"):
        answer = await send("GET", charity, owner_user, f"/beneficiaries/export.{kind}")
        assert answer.status_code == 200 and answer.content
        if kind == "csv":
            assert "Mary" in answer.text and "theirs" not in answer.text


@pytest.fixture
def exporters(charity, make_user):
    """Two people who may export; only the second may see sensitive fields."""
    modules_on(charity)
    export = (VIEW, "beneficiaries.export")
    return (
        staff_with(charity, make_user, "exporter@example.org", *export, unlocked=False),
        staff_with(charity, make_user, "trusted@example.org", *export, SENSITIVE, unlocked=False),
    )


async def test_an_export_leaves_sensitive_columns_empty_without_the_permission(send, charity, exporters, person):
    exporter, trusted = exporters

    async def cells(user) -> dict:
        header, row = list(
            csv.reader(io.StringIO((await send("GET", charity, user, "/beneficiaries/export.csv")).text))
        )
        book = load_workbook(io.BytesIO((await send("GET", charity, user, "/beneficiaries/export.xlsx")).content))
        titles, values = list(book.active.iter_rows(values_only=True))
        sheet = {title: str(value or "") for title, value in zip(titles, values, strict=True)}
        out = dict(zip(header, row, strict=True))
        columns = ("national_id_number", "phone", "vulnerability")
        assert [out[c].lstrip("'") for c in columns] == [sheet[c] for c in columns]
        assert out["first_name"] == person.first_name
        return {c: out[c] for c in columns}

    assert set((await cells(exporter)).values()) == {""}
    assert (await cells(trusted))["national_id_number"] == person.national_id_number


async def test_the_lookup_matches_every_word_and_shows_the_last_aid(send, charity, officer, reader, person, household):
    son = await Beneficiary.objects.acreate(charity=charity, household=household, code="B-2", first_name="John")
    await Beneficiary.objects.acreate(charity=charity, code="B-3", first_name="Mary", last_name="Other")
    give = Distribution.objects.acreate
    await give(charity=charity, household=household, aid_type="food_parcel", distributed_at=date(2026, 9, 1))
    await give(charity=charity, beneficiary=person, aid_type="winter_kit", distributed_at=date(2026, 10, 2))
    await give(
        charity=charity, beneficiary=person, aid_type="cash", distributed_at=date(2026, 10, 9), status="cancelled"
    )

    async def find(user, **params) -> dict:
        return (await send("GET", charity, user, "/beneficiaries/lookup", params=params)).json()

    [row] = (await find(officer, q="mary exam"))["results"]
    assert (row["id"], row["household_code"], row["household_member_count"]) == (str(person.id), "H-1", 2)
    assert (row["last_aid_at"], row["last_aid_type"]) == ("2026-10-02", "winter_kit")
    assert row["phone"] == person.phone
    # Aid given to the household counts for a member without any of their own.
    [other] = (await find(officer, q="B-2"))["results"]
    assert (other["id"], other["last_aid_at"]) == (str(son.id), "2026-09-01")
    assert (await find(officer, q="H-1"))["count"] == 2
    newest = await find(officer, limit=1)
    assert (newest["count"], [r["code"] for r in newest["results"]]) == (3, ["B-3"])
    [masked] = (await find(reader, q="mary exam"))["results"]
    assert masked["phone"] == "" and masked["sensitive_hidden"] is True
