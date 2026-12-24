"""An organization's own fields on child files and their households: definitions, values, sensitive ones."""

import io

import pytest
from asgiref.sync import sync_to_async
from openpyxl import load_workbook

from apps.orphans.models import OrphanFile
from tests.child_files import BROTHER, PROGRAM, TEAM, astaff, make_file, modules_on, new_household, send, staff_with

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM)


@pytest.fixture
def household(charity):
    return new_household(charity)


async def _define(client, charity, user, label: str, **body) -> dict:
    response = await send(client, "POST", charity, user, "/custom-fields", {"label": label, **body})
    assert response.status_code == 201, response.text
    return response.json()


async def _fill(client, charity, user, made, **body):
    return await send(client, "PATCH", charity, user, f"/{made['id']}", body)


async def _sheet(client, charity, user) -> list[tuple]:
    answer = await send(client, "GET", charity, user, "/export.xlsx")
    assert answer.status_code == 200, answer.text
    return list(load_workbook(io.BytesIO(answer.content)).active.iter_rows(values_only=True))


async def test_a_field_is_defined_filled_filtered_exported_and_retired(client, charity, staff, household):
    club = await _define(client, charity, staff, "Sports club", field_type="select", options=["Chess", "Swimming"])
    assert (club["key"], club["column"]) == ("sports_club", "custom.sports_club")
    await _define(client, charity, staff, "Has library card", field_type="yes_no")
    await _define(client, charity, staff, "House owner", target="household")
    made = await make_file(client, charity, staff, household)
    sibling = await make_file(client, charity, staff, household, child=BROTHER)
    filled = await _fill(
        client, charity, staff, made, custom={"sports_club": "chess", "has_library_card": True},
        household_custom={"house_owner": "Rented"},
    )  # fmt: skip
    # Matched to the option as it was defined; one household has one value for all its children.
    assert filled.json()["custom"] == {"sports_club": "Chess", "has_library_card": True}
    read = (await send(client, "GET", charity, staff, f"/{sibling['id']}")).json()
    assert (read["custom"], read["household_custom"]) == ({}, {"house_owner": "Rented"})
    for values, code in (
        ({"sports_club": "Tennis"}, "error.orphans.custom_invalid_choice"),
        ({"nothing": 1}, "error.orphans.custom_field_unknown"),
    ):
        refused = await _fill(client, charity, staff, made, custom=values)
        assert (refused.status_code, refused.json()["detail"]) == (400, code)
    wanted = [("custom", "has_library_card:true"), ("custom", "sports_club:Chess")]
    found = await send(client, "GET", charity, staff, "", params=wanted)
    assert [row["id"] for row in found.json()["items"]] == [made["id"]]
    header, *rows = await _sheet(client, charity, staff)
    assert {"Sports club", "Has library card", "House owner"} <= set(header)
    row = next(row for row in rows if row[0] == made["file_number"])
    assert (row[header.index("Sports club")], row[header.index("House owner")]) == ("Chess", "Rented")

    # A field in use is never deleted, only retired: hidden, its values kept.
    refused = await send(client, "DELETE", charity, staff, f"/custom-fields/{club['id']}")
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.orphans.custom_field_in_use")
    retired = await send(client, "PATCH", charity, staff, f"/custom-fields/{club['id']}", {"retired": True})
    assert (retired.json()["retired"], retired.json()["value_count"]) == (True, 1)
    assert "sports_club" not in (await send(client, "GET", charity, staff, f"/{made['id']}")).json()["custom"]
    assert (await OrphanFile.objects.aget(id=made["id"])).custom_values["sports_club"] == "Chess"


async def test_another_organization_neither_reads_nor_fills_the_fields(
    client, charity, other_charity, staff, household, make_user
):
    field = await _define(client, charity, staff, "Goal")
    await sync_to_async(modules_on)(other_charity)
    theirs = await astaff(other_charity, make_user, "theirs@example.org", *TEAM)
    assert (await send(client, "GET", other_charity, theirs, "/custom-fields")).json() == []
    home = await sync_to_async(new_household)(other_charity)
    made = await make_file(client, other_charity, theirs, home)
    refused = await _fill(client, other_charity, theirs, made, custom={"goal": "x"})
    assert refused.json()["detail"] == "error.orphans.custom_field_unknown"
    assert (await send(client, "GET", charity, theirs, "/custom-fields")).status_code == 403
    path = f"/custom-fields/{field['id']}"
    assert (await send(client, "PATCH", other_charity, theirs, path, {"label": "x"})).status_code == 404


async def test_a_sensitive_field_follows_the_identity_permission(client, charity, staff, household, make_user):
    await _define(client, charity, staff, "Registry code", sensitive=True)
    await _define(client, charity, staff, "Goal")
    made = await make_file(client, charity, staff, household)
    worker = await astaff(charity, make_user, "worker@example.org", PROGRAM, "orphans.edit", "orphans.export")
    refused = await _fill(client, charity, worker, made, custom={"registry_code": "R-77"})
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.orphans.identity_forbidden")
    filled = await _fill(client, charity, staff, made, custom={"registry_code": "R-77", "goal": "School"})
    assert filled.json()["custom"] == {"goal": "School"}  # never on the file itself, also for who may open it
    filtered = await send(client, "GET", charity, staff, "", params={"custom": "registry_code:R-77"})
    assert filtered.status_code == 400  # and no search by its value
    for path in (f"/{made['id']}", f"/{made['id']}/history", ""):
        assert "R-77" not in (await send(client, "GET", charity, worker, path)).text, path
    assert "Registry code" not in (await _sheet(client, charity, worker))[0]
    opened = await send(client, "POST", charity, staff, f"/{made['id']}/identity")
    assert opened.json()["custom"] == {"registry_code": "R-77"}


async def test_only_an_identity_holder_makes_a_sensitive_field_ordinary(client, charity, staff, household, make_user):
    sealed = await _define(client, charity, staff, "Registry code", sensitive=True)
    goal = await _define(client, charity, staff, "Goal")
    made = await make_file(client, charity, staff, household)
    await _fill(client, charity, staff, made, custom={"goal": "School"})
    keeper = await astaff(charity, make_user, "keeper@example.org", PROGRAM, "orphans.settings")
    refused = await send(client, "PATCH", charity, keeper, f"/custom-fields/{sealed['id']}", {"sensitive": False})
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.orphans.identity_forbidden")
    # Turned sensitive later: the older entries of the books stop showing its values too.
    hidden = await send(client, "PATCH", charity, keeper, f"/custom-fields/{goal['id']}", {"sensitive": True})
    assert hidden.status_code == 200, hidden.text
    assert "School" not in (await send(client, "GET", charity, keeper, f"/{made['id']}/history")).text


async def test_defining_a_field_needs_the_settings_permission(client, charity, staff, make_user):
    worker = await astaff(charity, make_user, "worker@example.org", PROGRAM, "orphans.edit")
    assert (await send(client, "POST", charity, worker, "/custom-fields", {"label": "Goal"})).status_code == 403
    assert (await send(client, "GET", charity, worker, "/custom-fields")).status_code == 200
