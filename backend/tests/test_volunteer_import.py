"""Volunteer spreadsheet import: what a preview shows to whom, what a commit writes, the age rule, and the undo."""

import io
import json
from datetime import date

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from api.table_import.mapping import auto_map
from api.volunteers import import_fields
from apps.history.models import ChangeLog
from apps.volunteers.models import Volunteer, VolunteerSkill
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.task_helpers import url

pytestmark = pytest.mark.django_db(transaction=True)

HEADER = ["Full name", "Email", "Phone", "Date of birth", "Gender", "City", "Skills", "Status", "Ulusal kimlik no",
          "Notlar"]  # fmt: skip
FIELDS = ["full_name", "email", "phone", "date_of_birth", "gender", "city", "skills", "status", "national_id_number",
          "notes"]  # fmt: skip
CHILD_BIRTH = f"{timezone.localdate().year - 10}-01-01"


def line(name="Helper Example", email="helper@example.org", phone="", birth="", gender="", city="", skills="",
         status="", number="", notes="") -> list:  # fmt: skip
    return [name, email, phone, birth, gender, city, skills, status, number, notes]


FULL = line("HELPER EXAMPLE", "Helper@Example.org", "0555 000 00 01", "12.04.1990", "female", "Sampletown",
            "First aid, Photography", "active", "TEST-0001", "Private note")  # fmt: skip


def sheet(*rows: list, header=None) -> bytes:
    workbook = Workbook()
    for row in [header or HEADER, *rows]:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def new_volunteer(charity, email, **fields) -> Volunteer:
    code = f"V-T-{Volunteer.objects.count() + 1}"
    return Volunteer.objects.create(
        charity=charity, code=code, email=email, **{"first_name": "Known", "last_name": "Person", **fields}
    )


@pytest.fixture(autouse=True)
def _module_on(charity, other_charity):
    for organization in (charity, other_charity):
        switch_modules(organization, volunteers=True)


async def send(client, charity, user, step: str, content: bytes, *, mapping=FIELDS, **options):
    data = {} if mapping is None else {"mapping": json.dumps(mapping)}
    if options:
        data["options"] = json.dumps(options)
    return await client.post(
        url(charity, f"/volunteers/import/{step}"),
        files={"file": ("volunteers.xlsx", content)},
        data=data,
        headers=auth_headers(user),
    )


async def preview(client, charity, user, *rows, **kwargs) -> dict:
    response = await send(client, charity, user, "preview", sheet(*rows), **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


async def commit(client, charity, user, *rows, **options) -> dict:
    response = await send(client, charity, user, "commit", sheet(*rows), **options)
    assert response.status_code == 200, response.text
    return response.json()


def codes(issues) -> set[str]:
    return {issue["code"] for issue in issues}


# ── access ──


async def test_the_import_asks_for_its_permission_in_this_organization(
    client, charity, other_charity, owner_user, member_user, member_membership, make_user
):
    editor = await sync_to_async(member_with)(
        charity, make_user, "editor@example.org", "volunteers.view", "volunteers.create", "volunteers.edit"
    )
    content = sheet(FULL)
    for organization, user in ((charity, editor), (charity, member_user), (other_charity, owner_user)):
        for step in ("preview", "commit"):
            assert (await send(client, organization, user, step, content)).status_code == 403
        template = url(organization, "/volunteers/import/template.xlsx")
        assert (await client.get(template, headers=auth_headers(user))).status_code == 403
    assert (await client.get(url(charity, "/volunteers/import/template.xlsx"))).status_code == 401
    assert not await Volunteer.objects.aexists()


async def test_filling_in_known_volunteers_is_editing_them(client, charity, make_user):
    importer = await sync_to_async(member_with)(charity, make_user, "importer@example.org", "volunteers.import")
    known = await sync_to_async(new_volunteer)(charity, "helper@example.org")
    refused = await send(client, charity, importer, "commit", sheet(FULL), on_duplicate="update_empty")
    assert refused.status_code == 403
    await known.arefresh_from_db()
    assert known.city == ""
    body = await preview(client, charity, importer, FULL)
    # Without `volunteers.view` the match is said, not who it is.
    assert body["can_update"] is False and body["rows"][0]["duplicate"]["volunteer"] is None


async def test_private_values_are_not_echoed_to_someone_who_may_not_read_them(client, charity, owner_user, make_user):
    await sync_to_async(new_volunteer)(charity, "other@example.org", national_id_number="TEST-0001")
    importer = await sync_to_async(member_with)(
        charity, make_user, "importer@example.org", "volunteers.import", "volunteers.view"
    )
    body = await preview(client, charity, importer, FULL)
    [row] = body["rows"]
    assert row["hidden"] == ["national_id_number", "notes"] and row["duplicate"]["by"] == ["sensitive"]
    columns = {c["field"]: c for c in body["columns"]}
    for field in ("national_id_number", "notes"):
        assert (columns[field]["samples"], columns[field]["samples_hidden"]) == ([], True)
    assert "TEST-0001" not in json.dumps(body) and "Private note" not in json.dumps(body)
    assert (await preview(client, charity, owner_user, FULL))["rows"][0]["values"]["national_id_number"] == "TEST-0001"


# ── preview ──


async def test_a_preview_cleans_flags_and_writes_nothing(client, charity, owner_user):
    body = await preview(
        client, charity, owner_user, FULL,
        line("Second Example", "second@example.org", birth="1985-13-40", status="risk"),
        line("Oneword", "third@example.org"), line("Bad Mail", "bad@"),
    )  # fmt: skip
    first, second, third, fourth = body["rows"]
    assert (first["values"]["first_name"], first["values"]["email"]) == ("Helper", "helper@example.org")
    assert (first["values"]["phone"], first["values"]["date_of_birth"]) == ("+90 555 000 00 01", "1990-04-12")
    assert [s["name"] for s in first["values"]["skills"]] == ["First aid", "Photography"]
    # A status that only time gives ("risk") is not taken from a file.
    assert {"date_invalid", "status_unknown"} <= codes(second["warnings"]) and second["errors"] == []
    assert codes(third["errors"]) == {"last_name_required"} and codes(fourth["errors"]) == {"email_invalid"}
    assert (body["summary"]["total"], body["summary"]["valid"]) == (4, 2)
    assert not await Volunteer.objects.aexists()


async def test_people_already_known_or_twice_in_the_file_are_found(client, charity, other_charity, owner_user):
    known = await sync_to_async(new_volunteer)(
        charity, "known@example.org", phone="+90 555 000 00 02", national_id_number="TEST-0002"
    )
    await sync_to_async(new_volunteer)(other_charity, "elsewhere@example.org")
    rows = (await preview(
        client, charity, owner_user,
        line(email="KNOWN@example.org"),
        line(email="new1@example.org", phone="0555 000 00 02"),
        line(email="new2@example.org", number="TEST-0002"),
        line(email="twice@example.org", phone="0555 000 00 03"),
        line(email="twice@example.org"),
        line(email="sibling@example.org", phone="05550000003"),
        line(email="elsewhere@example.org"),
    ))["rows"]  # fmt: skip
    by_mail, by_phone, by_number, first, again, same_phone, elsewhere = rows
    assert [r["duplicate"]["by"] for r in (by_mail, by_phone, by_number)] == [["email"], ["phone"], ["national_id"]]
    assert by_mail["duplicate"]["volunteer"]["id"] == str(known.id)
    assert by_mail["actions"] == {"skip": "skip", "update_empty": "update", "create_anyway": "skip"}
    assert by_phone["actions"]["create_anyway"] == "create"  # one family, one phone
    assert first["duplicate"] is None and codes(again["errors"]) == {"email_duplicate_in_file"}
    assert same_phone["duplicate"] == {"source": "file", "by": ["phone"], "volunteer": None, "row": 5}
    assert elsewhere["duplicate"] is None  # another organization's people are not mentioned


async def test_unknown_columns_must_be_mapped_before_a_commit(client, charity, owner_user):
    content = sheet(["Helper", "Example", "helper@example.org"], header=["One", "Two", "Three"])
    guessed = (await send(client, charity, owner_user, "preview", content, mapping=None)).json()
    assert guessed["missing_required"] == ["first_name", "last_name", "email"]
    for mapping, code in (
        (None, "required_fields_missing"),
        (["email", "email", None], "duplicate_field"),
        (["first_name", "last_name", "is_superuser"], "unknown_field"),
    ):
        response = await send(client, charity, owner_user, "commit", content, mapping=mapping)
        assert (response.status_code, response.json()["detail"]) == (400, f"error.import.{code}")
    options = await send(client, charity, owner_user, "commit", content, on_duplicate="merge")
    assert (options.status_code, options.json()["detail"]) == (400, "error.import.invalid_options")
    assert not await Volunteer.objects.aexists()


# ── commit ──


async def test_a_commit_makes_volunteers_and_a_dry_run_makes_none(client, charity, owner_user):
    rows = (FULL, line("Second Example", "second@example.org"), line("Oneword", "third@example.org"))
    trial = await commit(client, charity, owner_user, *rows, dry_run=True)
    assert (trial["created"], trial["dry_run"], trial["request_id"]) == (2, True, None)
    assert not await Volunteer.objects.aexists() and not await ChangeLog.objects.filter(source="import").aexists()

    done = await commit(client, charity, owner_user, *rows, default_status="approved")
    assert (done["created"], done["failed"]) == (2, 1)
    assert codes(done["rows"][2]["errors"]) == {"last_name_required"}
    first = await Volunteer.objects.aget(charity=charity, email="helper@example.org")
    assert (first.status, first.national_id_number, first.notes_internal) == ("active", "TEST-0001", "Private note")
    assert first.date_of_birth == date(1990, 4, 12) and first.dob_verified_at is None
    assert await first.skills.acount() == 2
    assert (await Volunteer.objects.aget(email="second@example.org")).status == "approved"


async def test_what_happens_to_a_known_person_is_the_importers_choice(client, charity, owner_user):
    known = await sync_to_async(new_volunteer)(charity, "known@example.org", phone="+90 555 000 00 02", gender="male")
    await VolunteerSkill.objects.acreate(volunteer=known, name="First Aid")
    row = line("Other Name", "known@example.org", gender="female", city="Sampletown", skills="first aid, Driving",
               status="active")  # fmt: skip
    skipped = await commit(client, charity, owner_user, row, on_duplicate="skip")
    assert skipped["skipped"] == 1
    filled = await commit(client, charity, owner_user, row, on_duplicate="update_empty")
    assert filled["updated"] == 1
    await known.arefresh_from_db()
    # Only what was empty: the name, the gender and the status stay as they were.
    assert (known.city, known.first_name, known.gender, known.status) == ("Sampletown", "Known", "male", "applied")
    assert sorted([s.name async for s in known.skills.all()]) == ["Driving", "First Aid"]
    assert (await commit(client, charity, owner_user, row, on_duplicate="update_empty"))["unchanged"] == 1

    sibling = line(email="sibling@example.org", phone="0555 000 00 02")
    anyway = await commit(client, charity, owner_user, row, sibling, on_duplicate="create_anyway")
    assert (anyway["created"], anyway["skipped"]) == (1, 1)  # one address is one person, a phone may be shared


async def test_an_import_is_undone_in_one_step_and_can_be_made_again(client, charity, owner_user):
    rows = (FULL, line("Second Example", "second@example.org"))
    done = await commit(client, charity, owner_user, *rows)
    entries = [e async for e in ChangeLog.objects.filter(charity=charity, request_id=done["request_id"])]
    assert {e.source for e in entries} == {"import"} and {e.actor_id for e in entries} == {owner_user.id}
    assert "TEST-0001" not in str([e.changes for e in entries])
    undo = await client.post(
        url(charity, f"/history/requests/{done['request_id']}/revert"), headers=auth_headers(owner_user)
    )
    assert undo.status_code == 200, undo.text
    assert not await Volunteer.objects.filter(is_deleted=False).aexists()
    assert not await VolunteerSkill.objects.aexists()

    shown = await preview(client, charity, owner_user, *rows)
    assert [r["actions"]["skip"] for r in shown["rows"]] == ["restore", "restore"]
    assert (await commit(client, charity, owner_user, *rows))["restored"] == 2
    assert await Volunteer.objects.filter(is_deleted=False).acount() == 2 == await Volunteer.objects.acount()


# ── nobody under 18 ──


async def test_a_file_never_makes_or_brings_back_a_volunteer_under_18(client, charity, owner_user):
    child = line("Young Example", "young@example.org", birth=CHILD_BIRTH)
    shown = await preview(client, charity, owner_user, child)
    assert codes(shown["rows"][0]["errors"]) == {"under_minimum_age"}
    # Staff verified the age and ended the record: a file without the date does not bring it back.
    ended = await sync_to_async(new_volunteer)(charity, "ended@example.org", date_of_birth=CHILD_BIRTH)
    await Volunteer.objects.filter(id=ended.id).aupdate(is_deleted=True)
    known = await sync_to_async(new_volunteer)(charity, "known@example.org")
    for mode in ("skip", "update_empty", "create_anyway"):
        done = await commit(
            client, charity, owner_user, child, line("Ended Example", "ended@example.org"),
            line("Known Person", "known@example.org", birth=CHILD_BIRTH), on_duplicate=mode,
        )  # fmt: skip
        assert (done["created"], done["restored"], done["updated"]) == (0, 0, 0), mode
    await ended.arefresh_from_db()
    await known.arefresh_from_db()
    assert ended.is_deleted and known.date_of_birth is None
    assert await Volunteer.objects.acount() == 2


# ── template ──


async def test_the_template_maps_itself_and_its_example_is_never_imported(client, charity, owner_user):
    response = await client.get(url(charity, "/volunteers/import/template.xlsx"), headers=auth_headers(owner_user))
    assert response.status_code == 200
    workbook = load_workbook(io.BytesIO(response.content))
    header = [cell.value for cell in workbook.worksheets[0][1]]
    assert None not in auto_map(header, import_fields.FIELDS)
    shown = await send(client, charity, owner_user, "preview", response.content, mapping=None)
    assert [codes(row["errors"]) for row in shown.json()["rows"]] == [{"template_example"}]
    done = await send(client, charity, owner_user, "commit", response.content, mapping=None)
    assert done.json()["created"] == 0 and not await Volunteer.objects.aexists()
