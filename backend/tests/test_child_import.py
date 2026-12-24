"""Child files from a spreadsheet: preview, dry run, commit, update of files already there, rollback."""

import io
import json

import pytest
from asgiref.sync import sync_to_async
from openpyxl import Workbook

from api.orphans import files as child_files_service
from apps.autonotify.models import AutoNotifySend
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold, BeneficiaryNote
from apps.orphans.models import OrphanDecision, OrphanFile, OrphanHouseholdValues, OrphanIdentity, OrphanImport
from tests.child_files import PROGRAM, TEAM, approve, astaff, modules_on, new_household, send, staff_with

pytestmark = pytest.mark.django_db(transaction=True)

BASE = ["Old code", "First name", "Last name", "Household code", "Head of household", "Father status",
        "Father death date", "City"]  # fmt: skip
CHILD = (
    ["First name", "Last name", "Household code", "Head of household"],
    [["Sara", "Example", "A-1", "Mary Example"]],
)


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM, "orphans.decide")


def _file(header: list, rows: list) -> dict:
    workbook = Workbook()
    for row in [header, *rows]:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return {"file": ("children.xlsx", buffer.getvalue(), "application/octet-stream")}


async def _preview(client, charity, user, header, rows, **options) -> dict:
    data = {"options": json.dumps(options)}
    answer = await send(client, "POST", charity, user, "/import/preview", files=_file(header, rows), data=data)
    assert answer.status_code == 200, answer.text
    return answer.json()


async def _commit(client, charity, user, header, rows, **options) -> dict:
    data = {"options": json.dumps({"dry_run": False, **options})}
    answer = await send(client, "POST", charity, user, "/import/commit", files=_file(header, rows), data=data)
    assert answer.status_code == 200, answer.text
    return answer.json()


async def _rollback(client, charity, user, done):
    return await send(client, "POST", charity, user, f"/imports/{done['import_id']}/rollback")


async def _seed(client, charity, user) -> dict:
    """Two siblings (Y-1, Y-2) in one household and a child (Y-3) in another; two deaths known by year only."""
    done = await _commit(client, charity, user, BASE, [
        ["Y-1", "Sara", "Example", "A", "Mary Example", "Deceased", "2015", "Sampletown"],
        ["Y-2", "Adam", "Example", "A", "Mary Example", "Deceased", "2015", "Sampletown"],
        ["Y-3", "Nora", "Other", "B", "Ruth Other", "Deceased", "03.04.2019", "Newtown"],
    ])  # fmt: skip
    assert done["created"] == 3, done
    return done


async def _by_code(charity, code: str) -> OrphanFile:
    return await OrphanFile.objects.select_related("household", "child").aget(charity=charity, legacy_code=code)


async def test_preview_dry_run_commit_and_rollback(client, charity, staff):
    header = ["Old code", "First name", "Last name", "Gender", "Date of birth", "Household code", "Head of household",
              "Program status"]  # fmt: skip
    rows = [
        [f"OLD-{n}", f"Child{n}", f"Family{n // 2}", "Girl" if n % 2 else "Boy", f"0{1 + n}.03.201{n}", f"A-{n // 2}",
         f"Mother{n // 2}", "Active"]
        for n in range(6)
    ]  # fmt: skip
    summary = (await _preview(client, charity, staff, header, rows))["summary"]
    assert (summary["valid"], summary["households"]) == (6, 3)
    dry = await _commit(client, charity, staff, header, rows, dry_run=True)
    assert (dry["created"], dry["dry_run"]) == (6, True)
    assert not await BeneficiaryHousehold.objects.filter(charity=charity).aexists()

    done = await _commit(client, charity, staff, header, rows)
    assert done["created"] == 6 and done["open_items"] == 6  # documents and consents are still to come
    assert await OrphanFile.objects.filter(charity=charity, status="active").acount() == 6
    assert await BeneficiaryHousehold.objects.filter(charity=charity).acount() == 3
    again = await _commit(client, charity, staff, header, rows, dry_run=True)
    assert (again["created"], again["skipped"]) == (0, 6)

    rolled = await _rollback(client, charity, staff, done)
    assert (rolled.status_code, rolled.json()["state"]) == (200, "rolled_back")
    for model in (OrphanFile, Beneficiary, BeneficiaryHousehold):
        assert not await model.objects.filter(charity=charity).aexists(), model
    assert (await _rollback(client, charity, staff, done)).status_code == 409


async def test_a_rollback_never_takes_work_done_since(client, charity, staff):
    done = await _commit(client, charity, staff, *CHILD)
    orphan = await OrphanFile.objects.aget(charity=charity)
    note = await BeneficiaryNote.objects.acreate(beneficiary_id=orphan.child_id, note="Visit note")
    for undo in (note.adelete, None):
        refused = await _rollback(client, charity, staff, done)
        assert (refused.status_code, refused.json()["detail"]) == (409, "error.orphans.rollback_blocked")
        if undo:
            await undo()
            await send(client, "PATCH", charity, staff, f"/{orphan.id}", {"grade": "4"})
    assert await OrphanFile.objects.filter(id=orphan.id).aexists()


async def test_the_import_needs_its_permission_and_stays_in_the_organization(
    client, charity, other_charity, staff, make_user
):
    done = await _commit(client, charity, staff, *CHILD)
    editor = await astaff(charity, make_user, "editor@example.org", PROGRAM, "orphans.edit")
    for path in ("/import/preview", "/import/commit"):
        assert (await send(client, "POST", charity, editor, path, files=_file(*CHILD))).status_code == 403
    assert (await _rollback(client, charity, editor, done)).status_code == 403
    await sync_to_async(modules_on)(other_charity)
    theirs = await astaff(other_charity, make_user, "theirs@example.org", *TEAM)
    assert (await _rollback(client, other_charity, theirs, done)).status_code == 404
    assert (await send(client, "GET", other_charity, theirs, "/imports")).json() == []


async def test_identity_columns_need_the_identity_permission(client, charity, staff, make_user):
    importer = await astaff(charity, make_user, "importer@example.org", PROGRAM, "orphans.edit", "orphans.import")
    header = ["First name", "Household code", "ID number", "Nationality"]
    rows = [["Sara", "A-1", "", ""], ["Adam", "A-1", "TEST-0001", ""]]
    preview = await _preview(client, charity, importer, header, rows)
    assert preview["identity_allowed"] is False and "TEST-0001" not in json.dumps(preview)
    done = await _commit(client, charity, importer, header, rows)
    # Only the row that carries a value is refused.
    assert [row["result"] for row in done["rows"]] == ["created", "failed"]
    assert done["rows"][1]["errors"] == [{"field": "id_number", "code": "identity_forbidden"}]
    assert not await OrphanIdentity.objects.exclude(id_number="").aexists()


async def test_a_status_from_the_list_is_kept_only_for_a_decider(client, charity, staff, make_user):
    importer = await astaff(charity, make_user, "importer@example.org", PROGRAM, "orphans.edit", "orphans.import")
    header = ["First name", "Household code", "Program status"]
    plain = await _commit(client, charity, importer, header, [["Sara", "A-1", "Active"]])
    assert plain["rows"][0]["warnings"] == [{"field": "status", "code": "status_needs_decision"}]
    rows = [["Adam", "B-1", "Active"], ["Nora", "C-1", "Awaiting decision"], ["Ruth", "D-1", "Suspended"]]
    kept = await _commit(client, charity, staff, header, rows)
    assert kept["rows"][2]["errors"] == [{"field": "status", "code": "status_needs_reason"}]
    statuses = {f.child.first_name: f.status async for f in OrphanFile.objects.select_related("child")}
    assert statuses == {"Sara": "candidate", "Adam": "active", "Nora": "awaiting_decision"}
    # The importer prepared the waiting decision: someone else takes it. No notice per imported row.
    waiting = await OrphanDecision.objects.aget(outcome="pending")
    assert waiting.prepared_by_id == staff.id
    own = await approve(client, charity, staff, waiting.id, to_status="active", note="My own")
    assert own.status_code == 403
    assert not await AutoNotifySend.objects.filter(rule_key="orphans.decision_waiting").aexists()


async def test_twins_and_repeated_codes_inside_one_file(client, charity, staff):
    header = ["Old code", "First name", "Last name", "Date of birth", "Household code"]
    rows = [
        ["Y-1", "Hannah", "Example", "01.03.2016", "A-1"],
        ["Y-2", "Hanna", "Example", "01.03.2016", "A-1"],
        ["y-1 ", "Nora", "Other", "05.05.2012", "B-1"],
    ]
    preview = await _preview(client, charity, staff, header, rows)
    assert preview["rows"][1]["duplicate"] == {"source": "file", "row": 2, "by": ["name"]}
    assert preview["rows"][2]["duplicate"] == {"source": "file", "row": 2, "by": ["legacy_code"]}
    skipped = await _commit(client, charity, staff, header, rows, dry_run=True)
    assert [row["result"] for row in skipped["rows"]] == ["created", "skipped", "skipped"]
    done = await _commit(client, charity, staff, header, rows[:2], on_duplicate="create")
    assert [row["result"] for row in done["rows"]] == ["created", "created"]


async def test_a_bad_row_fails_alone(client, charity, staff, monkeypatch):
    from django.db import DataError

    real = child_files_service.create_file

    def refusing(charity, user, access, data, **kwargs):
        if (data.get("child") or {}).get("first_name") == "Broken":
            raise DataError("value too long")
        return real(charity, user, access, data, **kwargs)

    monkeypatch.setattr(child_files_service, "create_file", refusing)
    header = ["First name", "Household code", "Grade", "Household phone"]
    rows = [
        ["Sara", "A-1", "x" * 60, ""],
        ["Adam", "A-1", "", "12"],
        ["Broken", "A-1", "", ""],
        ["Nora", "A-1", "3", ""],
    ]
    done = await _commit(client, charity, staff, header, rows)
    assert [row["result"] for row in done["rows"]] == ["failed", "failed", "failed", "created"]
    assert [row["errors"] for row in done["rows"][:3]] == [
        [{"field": "grade", "code": "too_long"}],
        [{"field": "household_phone", "code": "invalid_phone"}],
        [{"field": "", "code": "save_failed"}],
    ]


async def test_a_sibling_of_a_refused_row_gets_its_own_household(client, charity, staff):
    """The first row names a person of another household; the second must not land there with it."""
    other = await sync_to_async(new_household)(charity, "H-2026-0009", "Other Example")
    await Beneficiary.objects.acreate(
        charity=charity, household=other, first_name="Adam", last_name="Example", national_id_number="TEST-0001"
    )
    header = ["First name", "Last name", "Household code", "Head of household", "ID number"]
    rows = [["Adam", "Example", "A-1", "Mary Example", "TEST-0001"], ["Sara", "Example", "A-1", "Mary Example", ""]]
    done = await _commit(client, charity, staff, header, rows)
    assert done["rows"][0]["errors"][0]["code"] == "household_mismatch"
    assert done["rows"][1]["result"] == "created"
    assert (await OrphanFile.objects.aget(charity=charity)).household_id != other.id


# ── updating files that are already there ──


async def test_an_update_fills_new_columns_and_can_be_rolled_back(client, charity, staff):
    await _seed(client, charity, staff)
    header = ["Old code", "First name", "Household code", "District", "Family size", "Father name", "Source partner",
              "Notes"]  # fmt: skip
    rows = [
        ["y-1", "", "A", "Old Town", "4", "John Example", "Example Partner", "Likes to draw"],
        ["Y-3", "", "", "", "", "", "", ""],
        ["Y-9", "New", "A", "", "", "", "Example Partner", ""],
    ]
    preview = await _preview(client, charity, staff, header, rows, on_existing="update")
    assert [row["action"] for row in preview["rows"]] == ["update", "unchanged", "create"]
    done = await _commit(client, charity, staff, header, rows, on_existing="update")
    assert (done["created"], done["updated"], done["unchanged"]) == (1, 1, 1)
    first, new = await _by_code(charity, "Y-1"), await _by_code(charity, "Y-9")
    assert (first.father_name, first.household.district, first.household.family_size) == ("John Example", "Old Town", 4)
    assert first.child.notes == "Likes to draw" and new.household_id == first.household_id
    assert (await _rollback(client, charity, staff, done)).status_code == 200
    first = await _by_code(charity, "Y-1")
    assert (first.father_name, first.household.district, first.household.family_size, first.child.notes) == (
        "", "", None, "",
    )  # fmt: skip
    assert not await OrphanFile.objects.filter(legacy_code="Y-9").aexists()


async def test_an_update_never_empties_a_value_or_changes_the_status(client, charity, staff):
    await _seed(client, charity, staff)
    header = ["Old code", "Last name", "Father status", "City", "Program status"]
    row = ["Y-1", "", "Unknown", "Newtown", "Suspended"]
    done = await _commit(client, charity, staff, header, [row], on_existing="update")
    assert done["rows"][0]["fields"] == ["city"]
    assert done["rows"][0]["warnings"] == [{"field": "status", "code": "status_not_updated"}]
    after = await _by_code(charity, "Y-1")
    assert (after.child.last_name, after.father_status, after.status) == ("Example", "deceased", "candidate")
    again = await _commit(client, charity, staff, header, [row], on_existing="update")
    assert (again["updated"], again["unchanged"]) == (0, 1)


async def test_a_year_is_kept_as_a_year_until_the_day_is_known(client, charity, staff):
    await _seed(client, charity, staff)
    orphan = await _by_code(charity, "Y-1")
    assert (orphan.father_status_year, orphan.father_status_date) == (2015, None)
    header = ["Old code", "Father death date"]
    for value, result in (("02.05.2015", "updated"), ("2015", "unchanged"), ("2999", "failed")):
        done = await _commit(client, charity, staff, header, [["Y-1", value]], on_existing="update")
        assert done[result] == 1, value
    orphan = await _by_code(charity, "Y-1")
    assert (orphan.father_status_year, str(orphan.father_status_date)) == (None, "2015-05-02")


async def test_an_identity_update_needs_the_permission_and_is_not_undone(client, charity, staff, make_user):
    await _seed(client, charity, staff)
    team = await astaff(charity, make_user, "team@example.org", *(p for p in TEAM if p != "orphans.identity"))
    header, rows = ["Old code", "ID number", "City"], [["Y-1", "TEST-0001", "Newtown"]]
    refused = await _commit(client, charity, team, header, rows, on_existing="update")
    assert refused["rows"][0]["errors"][0]["code"] == "identity_forbidden"
    assert (await _by_code(charity, "Y-1")).household.city == "Sampletown"
    done = await _commit(client, charity, staff, header, rows, on_existing="update")
    assert done["updated"] == 1 and (await OrphanIdentity.objects.aget()).id_number == "TEST0001"
    # The books keep a sealed value only as "changed": there is nothing to put back.
    assert (await OrphanImport.objects.aget(id=done["import_id"])).restorable is False
    rolled = await _rollback(client, charity, staff, done)
    assert (rolled.status_code, rolled.json()["detail"]) == (409, "error.orphans.rollback_not_restorable")


async def test_codes_and_numbers_of_another_organization_match_nothing(
    client, charity, other_charity, staff, make_user
):
    await sync_to_async(modules_on)(other_charity)
    outsider = await astaff(other_charity, make_user, "outsider@example.org", *TEAM)
    await _seed(client, other_charity, outsider)
    row = ["Y-1", "Own", "Child", "K", "Own Mother", "Deceased", "", "Newtown"]
    done = await _commit(client, charity, staff, BASE, [row], on_existing="update")
    assert (done["created"], done["updated"]) == (1, 0)
    theirs = await _by_code(other_charity, "Y-1")
    assert (theirs.household.city, theirs.child.first_name) == ("Sampletown", "Sara")
    number = (await _by_code(other_charity, "Y-3")).file_number
    missing = await _commit(
        client, charity, staff, ["System file no", "City"], [[number, "Newtown"]], on_existing="update"
    )
    assert missing["rows"][0]["errors"][0]["code"] == "file_not_found"


async def test_the_organizations_own_fields_import_by_their_label(client, charity, staff):
    for field in ({"label": "Siblings", "field_type": "number"},
                  {"label": "House owner", "target": "household", "field_type": "select", "options": ["Own", "Rented"]}):  # fmt: skip
        assert (await send(client, "POST", charity, staff, "/custom-fields", field)).status_code == 201
    await _seed(client, charity, staff)
    header = ["Old code", "First name", "Household code", "Siblings", "House owner"]
    rows = [["Y-1", "", "A", "3", "rented"], ["Y-8", "New", "C", "1", "Own"], ["Y-3", "", "", "many", ""]]
    done = await _commit(client, charity, staff, header, rows, on_existing="update")
    assert (done["created"], done["updated"], done["failed"]) == (1, 1, 1)
    assert done["rows"][2]["errors"] == [{"field": "custom.siblings", "code": "invalid_number"}]
    first = await _by_code(charity, "Y-1")
    home = await OrphanHouseholdValues.objects.aget(household_id=first.household_id)
    assert (first.custom_values, home.values) == ({"siblings": 3}, {"house_owner": "Rented"})
    assert (await _rollback(client, charity, staff, done)).status_code == 200
    await home.arefresh_from_db()
    assert ((await _by_code(charity, "Y-1")).custom_values, home.values) == ({}, {})


async def test_the_template_can_be_imported_as_it_is(client, charity, staff):
    template = await send(client, "GET", charity, staff, "/import/template.xlsx")
    assert template.status_code == 200
    files = {"file": ("template.xlsx", template.content, "application/octet-stream")}
    preview = (await send(client, "POST", charity, staff, "/import/preview", files=files)).json()
    assert all(column["field"] for column in preview["columns"]), preview["columns"]
    assert preview["rows"] and all(row["errors"] == [] for row in preview["rows"])


async def test_a_protection_record_neither_blocks_a_rollback_nor_goes_with_it(client, charity, staff, make_user):
    """A refusal would tell the importer that a sealed record exists."""
    officer = await astaff(charity, make_user, "protection@example.org", "orphans.protection")
    done = await _commit(client, charity, staff, *CHILD)
    orphan = await OrphanFile.objects.select_related("household").aget(charity=charity)
    body = {"household_id": str(orphan.household_id), "orphan_id": str(orphan.id), "concern_type": "neglect",
            "risk_level": "high", "observed": "Sealed"}  # fmt: skip
    concern = (await send(client, "POST", charity, officer, "/protection", body)).json()
    rolled = await _rollback(client, charity, staff, done)
    assert rolled.status_code == 200 and "rotection" not in rolled.text
    assert not await OrphanFile.objects.filter(charity=charity).aexists()
    kept = (await send(client, "GET", charity, officer, f"/protection/{concern['id']}")).json()
    assert kept["household"] == {"id": None, "code": orphan.household.code}
    assert kept["orphan"] == {"id": None, "file_number": orphan.file_number}
