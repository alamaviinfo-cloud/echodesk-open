"""Household assessments from a spreadsheet: preview, dry run, commit, and a rollback that never deletes later work."""

import pytest
from asgiref.sync import sync_to_async

from apps.assessments.models import AssessmentImport, AssessmentMember, HouseholdAssessment
from apps.beneficiaries.models import (
    Beneficiary,
    BeneficiaryHousehold,
    BeneficiaryStatusLog,
    Distribution,
)
from apps.orphans.models import OrphanScore, ProtectionConcern
from tests.assessment_forms import commit, form, make_round, read, saved, sheet, upload, url
from tests.child_files import TEAM, make_file, modules_on, staff_with
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

ROWS = [
    ["X-1", "Ruth Sample", "+90 555 000 00 05", "North", "Hillside", "yes", "monthly food, winter kit", "Ruth Sample",
     "1979", "female", "head"],
    ["X-1", "", "", "", "", "", "", "Peter Sample", "2012", "male", "child"],
    ["X-2", "Paul Trial", "+90 555 000 00 06", "North", "Lakeside", "no", "", "Paul Trial", "1975", "male", "head"],
    ["X-3", "", "", "", "", "", "", "", "", "", ""],
]  # fmt: skip


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(
        charity, make_user, "staff@example.org", *TEAM, "assessments.view", "assessments.collect",
        "assessments.manage", "assessments.view_sensitive", "beneficiaries.view",
    )  # fmt: skip


async def _rollback(client, charity, user, done):
    return await client.post(
        url(charity, f"/assessments/imports/{done['import_id']}/rollback"), headers=auth_headers(user)
    )


async def test_preview_dry_run_commit_and_rollback(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    content = sheet(ROWS)
    preview = (
        await upload(client, charity, staff, "/assessments/import/preview", content, round_id=round_["id"])
    ).json()
    assert [column["field"] for column in preview["columns"]][:3] == ["household_ref", "head_full_name", "phone"]
    homes = {home["ref"]: home for home in preview["households"]}
    assert homes["X-1"]["members"] == 2
    assert "head_required" in [error["code"] for error in homes["X-3"]["errors"]]

    dry = (await commit(client, charity, staff, content, round_["id"], dry_run=True))["summary"]
    assert (dry["created"], dry["failed"]) == (2, 1)
    assert not await BeneficiaryHousehold.objects.filter(charity=charity).aexists()

    done = await commit(client, charity, staff, content, round_["id"])
    assert done["summary"]["created"] == 2 and done["import_id"]
    first = await HouseholdAssessment.objects.select_related("household").aget(legacy_code="X-1")
    assert (first.code, first.consent_given, first.household.community) == ("HHA-001", True, "North")
    assert first.interventions == ["monthly_food", "winter_kit"]
    assert await AssessmentMember.objects.filter(assessment=first).acount() == 2
    again = (await commit(client, charity, staff, content, round_["id"]))["summary"]
    assert (again["created"], again["skipped"]) == (0, 2)

    rolled = await _rollback(client, charity, staff, done)
    assert (rolled.status_code, rolled.json()["households"]) == (200, 2)
    for model in (HouseholdAssessment, Beneficiary, BeneficiaryHousehold):
        assert not await model.objects.filter(charity=charity).aexists(), model
    assert (await AssessmentImport.objects.aget(id=done["import_id"])).status == "rolled_back"


async def test_a_known_household_gets_a_new_version_and_gives_it_back(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    head = {"head_name": "Ruth Sample", "phone": "+90 555 000 00 05"}
    known = await saved(client, charity, staff, form(round_["id"], household=head, members=[]))
    done = await commit(client, charity, staff, sheet(ROWS[:3]), round_["id"])
    row = {home["ref"]: home for home in done["households"]}["X-1"]
    assert row["existing_household"] is True
    assert "existing_household_head_phone" in [warning["code"] for warning in row["warnings"]]
    newest = await HouseholdAssessment.objects.aget(household_id=known["household"]["id"], is_latest=True)
    assert (newest.version, newest.code) == (2, known["code"])
    assert (await _rollback(client, charity, staff, done)).status_code == 200
    back = await HouseholdAssessment.objects.aget(household_id=known["household"]["id"])
    assert (back.is_latest, back.version) == (True, 1)


async def test_later_work_blocks_the_rollback(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    done = await commit(client, charity, staff, sheet(ROWS[:3]), round_["id"])
    person = await Beneficiary.objects.aget(charity=charity, first_name="Peter")

    async def blockers() -> dict:
        answer = await _rollback(client, charity, staff, done)
        assert answer.status_code == 409, answer.text
        assert answer.json()["detail"]["code"] == "error.assessments.rollback_blocked"
        return answer.json()["detail"]["blockers"]

    aid = await Distribution.objects.acreate(charity=charity, beneficiary=person)
    assert "beneficiaries.Distribution" in await blockers()
    await aid.adelete()
    log = await BeneficiaryStatusLog.objects.acreate(beneficiary=person, from_status="registered", to_status="verified")
    assert await blockers() == {"beneficiaries.BeneficiaryStatusLog": 1}
    await log.adelete()
    person.relation = "grandchild"
    await person.asave()
    assert await blockers() == {"history.ChangeLog": 1}
    assert await Beneficiary.objects.filter(id=person.id).aexists()


async def test_a_child_file_blocks_the_rollback_by_name_only_for_the_programme(client, charity, staff, make_user):
    round_ = await make_round(client, charity, staff)
    done = await commit(client, charity, staff, sheet(ROWS[:3]), round_["id"])
    imported = await BeneficiaryHousehold.objects.aget(charity=charity, head_name="Paul Trial")
    await make_file(client, charity, staff, imported)
    manager = await sync_to_async(staff_with)(
        charity, make_user, "manager@example.org", "assessments.view", "assessments.manage", unlocked=False
    )
    hidden = await _rollback(client, charity, manager, done)
    assert hidden.status_code == 409 and "linked_records" in hidden.json()["detail"]["blockers"]
    assert "orphan" not in hidden.text.lower()
    seen = await _rollback(client, charity, staff, done)
    assert seen.status_code == 409 and "orphans.OrphanFile" in seen.json()["detail"]["blockers"]


async def test_a_rollback_lets_go_of_scores_and_protection_drafts(client, charity, staff):
    """They were made from the imported version: neither blocks, and a draft keeps only its household."""
    round_ = await make_round(client, charity, staff)
    head = {"head_name": "Ruth Sample", "phone": "+90 555 000 00 05"}
    known = await saved(client, charity, staff, form(round_["id"], household=head, members=[], origin_country="",
                                                     legal_status="", chronic_illness="", wg_walking=""))  # fmt: skip
    household = await BeneficiaryHousehold.objects.aget(id=known["household"]["id"])
    made = await make_file(client, charity, staff, household)
    done = await commit(client, charity, staff, sheet(ROWS[:3]), round_["id"])
    version = await HouseholdAssessment.objects.aget(household=household, is_latest=True)
    assert await OrphanScore.objects.filter(orphan_id=made["id"], assessment=version).aexists()
    concern = await ProtectionConcern.objects.acreate(
        charity=charity, household=household, source="assessment", source_assessment=version, status="draft"
    )
    rolled = await _rollback(client, charity, staff, done)
    assert rolled.status_code == 200, rolled.text
    await concern.arefresh_from_db()
    assert (concern.source_assessment_id, concern.household_id) == (None, household.id)
    assert str((await OrphanScore.objects.aget(orphan_id=made["id"])).assessment_id) == known["id"]


async def test_a_rent_written_with_thousands_is_imported_whole(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    header = ["Household code", "Head of household", "Consent", "Monthly rent"]
    written = {"6.500": "6500.00", "6,500.50": "6500.50", "6.5": "6.50", 6.5: "6.50"}
    rows = [[f"R-{n}", f"Head Sample{n}", "yes", rent] for n, rent in enumerate(written)]
    # Neither thousands nor cents, as text and as a calculated number: said, never guessed.
    unread = [["R-8", "Ruth Sample", "yes", "6500.500"], ["R-9", "Paul Trial", "yes", 412.125]]
    done = await commit(client, charity, staff, sheet([*rows, *unread], header), round_["id"])
    assert (done["summary"]["created"], done["summary"]["failed"]) == (4, 2)
    saved_rents = HouseholdAssessment.objects.order_by("legacy_code").values_list("monthly_rent", flat=True)
    assert [str(rent) async for rent in saved_rents] == list(written.values())


async def test_rows_without_consent_are_kept_with_a_warning(client, charity, staff):
    """The paper form was filled in long ago: the row stays, marked for someone to ask. A protection concern alone
    needs no consent."""
    round_ = await make_round(client, charity, staff)
    header = ["Household code", "Head of household", "Phone", "Consent", "Chronic illness", "Protection concern",
              "Member name"]  # fmt: skip
    rows = [
        ["X-7", "Ruth Sample", "+90 555 000 00 07", "no", "yes", "", "Ruth Sample"],
        ["X-8", "Paul Trial", "+90 555 000 00 08", "no", "", "yes", "Paul Trial"],
    ]
    done = await commit(client, charity, staff, sheet(rows, header), round_["id"])
    warned = {home["ref"]: [w["code"] for w in home["warnings"]] for home in done["households"]}
    assert "special_needs_consent" in warned["X-7"] and "special_needs_consent" not in warned["X-8"]
    alone = await HouseholdAssessment.objects.aget(legacy_code="X-8")
    assert (alone.consent_given, alone.protection_concern) == (False, True)
    missing = await read(client, charity, staff, "/assessments", consent_missing=True)
    assert {row["code"] for row in missing["results"]} >= {"HHA-001"}


async def test_the_same_child_twice_in_a_household_is_one_person(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    done = await commit(client, charity, staff, sheet([ROWS[0], ROWS[1], ROWS[1]]), round_["id"])
    assert (done["summary"]["created"], done["summary"]["review"]) == (1, 1)
    assert await Beneficiary.objects.filter(charity=charity, first_name="Peter").acount() == 1


async def test_an_import_of_another_organization_cannot_be_rolled_back(
    client, charity, other_charity, staff, make_user
):
    round_ = await make_round(client, charity, staff)
    done = await commit(client, charity, staff, sheet(ROWS[:3]), round_["id"])
    stranger = await sync_to_async(staff_with)(
        other_charity, make_user, "stranger@example.org", "assessments.view", "assessments.manage", unlocked=False
    )
    assert (await _rollback(client, other_charity, stranger, done)).status_code == 404
    mine = await upload(
        client, other_charity, stranger, "/assessments/import/commit", sheet(ROWS), round_id=round_["id"],
        dry_run="false",
    )  # fmt: skip
    assert mine.status_code == 404
    assert await HouseholdAssessment.objects.filter(charity=charity).acount() == 2
