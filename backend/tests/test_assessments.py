"""Household assessments: rounds and codes, versions, consent, the roster and its people, sync from a phone, the needs
map, and who may do each."""

import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async
from django.db import OperationalError
from fastapi import HTTPException

from api.assessments import services
from apps.assessments.models import AssessmentRound, HouseholdAssessment
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.files.models import private_storage
from apps.history.models import ChangeLog
from tests.assessment_forms import (
    ADAM,
    MARY,
    PHONE,
    SARA,
    SIGNATURE,
    form,
    make_round,
    next_version,
    read,
    save,
    saved,
    url,
)
from tests.child_files import staff_with
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

COLLECTOR = ("assessments.view", "assessments.collect")
GROUPS = ("assessments.view_identity", "assessments.view_health", "assessments.view_protection")
PLAIN = {"origin_country": "", "legal_status": "", "chronic_illness": "", "wg_walking": ""}


@pytest.fixture
def staff(charity, make_user):
    return staff_with(
        charity, make_user, "staff@example.org", *COLLECTOR, "assessments.manage", "assessments.view_sensitive",
        *GROUPS, "beneficiaries.view", "beneficiaries.edit", "beneficiaries.delete", unlocked=False,
    )  # fmt: skip


@pytest.fixture
def collector(charity, make_user):
    return staff_with(charity, make_user, "collector@example.org", *COLLECTOR, unlocked=False)


@pytest.fixture
def viewer(charity, make_user):
    return staff_with(charity, make_user, "viewer@example.org", "assessments.view", unlocked=False)


async def _post(client, charity, user, path: str, body: dict):
    return await client.post(url(charity, path), json=body, headers=auth_headers(user))


async def _sync(client, charity, user, *items: dict) -> list[dict]:
    items = [{"client_uuid": str(uuid.uuid4()), **item} for item in items]
    response = await _post(client, charity, user, "/assessments/sync", {"items": items})
    assert response.status_code == 200, response.text
    return response.json()["results"]


def _home(head: str, phone: str = "", community: str = "North") -> dict:
    return {"head_name": head, "phone": phone, "community": community}


def _refused(response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["detail"]) == (status, f"error.assessments.{code}")


# ── access ──


async def test_each_step_needs_its_permission(client, charity, staff, collector, viewer, make_user):
    round_ = await make_round(client, charity, staff)
    nobody = await sync_to_async(staff_with)(
        charity, make_user, "nobody@example.org", "beneficiaries.view", unlocked=False
    )
    assert (await client.get(url(charity, "/assessments"))).status_code == 401
    assert (await client.get(url(charity, "/assessments"), headers=auth_headers(nobody))).status_code == 403
    assert (await read(client, charity, viewer, "/assessments"))["count"] == 0
    assert (await save(client, charity, viewer, form(round_["id"]))).status_code == 403
    assert (await _post(client, charity, viewer, "/assessments/sync", {"items": []})).status_code == 403
    made = await saved(client, charity, collector, form(round_["id"]))
    new_round = {"name": "x", "code_prefix": "XYZ"}
    assert (await _post(client, charity, collector, "/assessment-rounds", new_round)).status_code == 403
    for path in ("/assessments/export?format=csv", "/assessments/imports", "/assessments/import/template.xlsx"):
        assert (await client.get(url(charity, path), headers=auth_headers(collector))).status_code == 403, path
    one = url(charity, f"/assessments/{made['id']}")
    assert (await client.delete(one, headers=auth_headers(collector))).status_code == 403


async def test_another_organization_reaches_nothing(client, charity, other_charity, staff, make_user):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"]))
    stranger = await sync_to_async(staff_with)(
        other_charity, make_user, "stranger@example.org", *COLLECTOR, "assessments.manage", unlocked=False
    )
    one = url(other_charity, f"/assessments/{made['id']}")
    assert (await client.get(one, headers=auth_headers(stranger))).status_code == 404
    assert (await client.delete(one, headers=auth_headers(stranger))).status_code == 404
    assert (await read(client, other_charity, stranger, "/assessments"))["count"] == 0
    theirs = await make_round(client, other_charity, stranger)
    my_household = form(theirs["id"], household_id=made["household"]["id"], **PLAIN)
    assert (await save(client, other_charity, stranger, my_household)).status_code == 404
    assert (await save(client, other_charity, stranger, form(round_["id"], **PLAIN))).status_code == 404


# ── rounds, codes, versions ──


async def test_codes_follow_the_round_and_versions_keep_them(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"]))
    assert (first["code"], first["version"], first["is_latest"]) == ("HHA-001", 1, True)
    other = form(round_["id"], household=_home("Ruth Other", "+90 555 000 00 02"), members=[])
    assert (await saved(client, charity, staff, other))["code"] == "HHA-002"
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=[]))
    assert (second["code"], second["version"], second["previous_id"]) == ("HHA-001", 2, first["id"])
    assert [v["version"] for v in second["versions"]] == [2, 1]
    old = await read(client, charity, staff, f"/assessments/{first['id']}")
    assert old["is_latest"] is False and old["head_full_name"] == "Mary Example"
    # Based on a version that is no longer the newest: somebody saved another one meanwhile.
    _refused(await save(client, charity, staff, next_version(first, round_["id"], members=[])), 409, "stale_version")
    later = await make_round(client, charity, staff, prefix="HHB")
    third = await saved(client, charity, staff, form(later["id"], household_id=first["household"]["id"], members=[]))
    assert third["code"] == "HHB-001"


async def test_a_round_checks_its_prefix_targets_and_state(client, charity, staff):
    await make_round(client, charity, staff)
    for body, status, code in (
        ({"code_prefix": "hha"}, 409, "prefix_taken"),
        ({"code_prefix": "A-1"}, 422, "invalid_prefix"),
        ({"code_prefix": "NEW", "targets": {"nonsense": 3}}, 422, "invalid_target"),
    ):
        answer = await _post(client, charity, staff, "/assessment-rounds", {"name": "x", **body})
        _refused(answer, status, code)
    closed = await make_round(client, charity, staff, prefix="OLD", status="closed")
    _refused(await save(client, charity, staff, form(closed["id"])), 409, "round_closed")


async def test_a_used_code_is_never_given_again(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    await saved(client, charity, staff, form(round_["id"], members=[]))
    second = await saved(
        client, charity, staff, form(round_["id"], household=_home("Ruth Other", "+90 555 000 00 02"), members=[])
    )
    one = url(charity, f"/assessments/{second['id']}")
    assert (await client.delete(one, headers=auth_headers(staff))).status_code == 204
    third = form(round_["id"], household=_home("Nora Other", "+90 555 000 00 03"), members=[])
    assert (await saved(client, charity, staff, third))["code"] == "HHA-003"
    # Even a counter that was moved back hands out the next unused number.
    await AssessmentRound.objects.filter(id=round_["id"]).aupdate(last_number=0)
    fourth = form(round_["id"], household=_home("Hannah Other", "+90 555 000 00 04"), members=[])
    assert (await saved(client, charity, staff, fourth))["code"] == "HHA-004"


async def test_a_new_version_needs_every_level_in_view(client, charity, staff, make_user):
    """A copy of an older version carries its values: whoever cannot see them all would save them blindly."""
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[]))
    partial = await sync_to_async(staff_with)(
        charity, make_user, "partial@example.org", *COLLECTOR, "assessments.view_sensitive", unlocked=False
    )
    based = next_version(first, round_["id"], members=[])
    _refused(await save(client, charity, partial, based), 403, "version_blocked")
    [answer] = await _sync(client, charity, partial, based)
    assert (answer["status"], answer["error"]) == ("rejected", "error.assessments.version_blocked")
    # A fresh visit of the same household copies nothing.
    based.pop("based_on_id")
    assert (await save(client, charity, partial, based)).status_code == 201


async def test_a_household_with_assessments_is_not_deleted(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[]))
    home = url(charity, f"/households/{first['household']['id']}")
    assert (await client.delete(home, headers=auth_headers(staff))).status_code == 409
    assert await HouseholdAssessment.objects.filter(id=first["id"]).aexists()
    await client.delete(url(charity, f"/assessments/{first['id']}"), headers=auth_headers(staff))
    assert (await client.delete(home, headers=auth_headers(staff))).status_code == 204


# ── consent ──


async def test_special_values_need_consent_on_the_form_and_the_phone(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    without = form(round_["id"], consent_given=False)
    _refused(await save(client, charity, staff, without), 422, "special_needs_consent")
    [answer] = await _sync(client, charity, staff, without)
    assert (answer["status"], answer["error"]) == ("rejected", "error.assessments.special_needs_consent")
    # "Prefer not to say" shares nothing.
    plain = {**PLAIN, "legal_status": "prefer_not_to_say"}
    assert (await save(client, charity, staff, form(round_["id"], consent_given=False, **plain))).status_code == 201


async def test_a_protection_concern_is_kept_without_consent_and_carries_nothing_else(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    concern = {**PLAIN, "consent_given": False, "protection_concern": True}
    for extra in ({"wg_walking": "a_lot_of_difficulty"}, {"legal_status": "unregistered"}):
        refused = await save(client, charity, staff, form(round_["id"], **{**concern, **extra}))
        _refused(refused, 422, "special_needs_consent")
    assert not await HouseholdAssessment.objects.filter(charity=charity).aexists()
    made = await saved(client, charity, staff, form(round_["id"], **concern))
    assert made["protection_concern"] is True and made["consent_given"] is False


async def test_a_refused_save_leaves_no_signature_file(client, charity, staff):
    def stored() -> int:
        folder = f"assessments/{charity.id}"
        storage = private_storage()

        def count(path: str) -> int:
            try:
                folders, files = storage.listdir(path)
            except FileNotFoundError:
                return 0
            return len(files) + sum(count(f"{path}/{name}") for name in folders)

        return count(folder)

    round_ = await make_round(client, charity, staff)
    stranger = await Beneficiary.objects.acreate(charity=charity, first_name="Ruth")
    foreign_row = [{"given_name": "Ruth", "beneficiary_id": str(stranger.id)}]
    refused = await save(
        client, charity, staff, form(round_["id"], consent_signature_data=SIGNATURE, members=foreign_row)
    )
    _refused(refused, 400, "member_not_in_household")
    assert await sync_to_async(stored)() == 0
    made = await saved(client, charity, staff, form(round_["id"], consent_signature_data=SIGNATURE, members=[]))
    assert made["consent_signature_url"] and await sync_to_async(stored)() == 1


# ── the roster ──


async def test_the_roster_links_known_people_and_asks_about_similar_ones(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"]))
    assert {m["match_status"] for m in first["members"]} == {"created"}
    rows = [
        {**MARY, "given_name": "MARY", "family_name": "example"},
        {**SARA, "family_name": "Exampel J.", "birth_year": 2016},
        {"given_name": "Peter", "family_name": "Example", "birth_year": 2024, "relation": "child"},
    ]
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=rows))
    assert [m["match_status"] for m in second["members"]] == ["linked", "review", "created"]
    assert second["review_count"] == 1
    assert await Beneficiary.objects.filter(household_id=first["household"]["id"]).acount() == 4
    review = second["members"][1]
    sara = next(m["beneficiary_id"] for m in first["members"] if m["given_name"] == "Sara")
    assert (review["beneficiary_id"], review["candidate_ids"]) == (None, [sara])
    path = f"/assessments/{second['id']}/members/{review['id']}/resolve"
    linked = await _post(client, charity, staff, path, {"action": "link", "beneficiary_id": sara})
    assert (linked.status_code, linked.json()["match_status"]) == (200, "linked")
    _refused(await _post(client, charity, staff, path, {"action": "create"}), 409, "member_not_in_review")


async def test_candidates_are_named_only_to_who_reads_the_roster(client, charity, staff, viewer):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"]))
    similar = [{**SARA, "family_name": "Exampel J.", "birth_year": 2016}]
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=similar))
    [seen] = (await read(client, charity, staff, f"/assessments/{second['id']}"))["members"]
    assert [c["given_name"] for c in seen["candidates"]] == ["Sara"]
    [hidden] = (await read(client, charity, viewer, f"/assessments/{second['id']}"))["members"]
    assert (hidden["candidates"], hidden["candidate_ids"], hidden["given_name"]) == ([], [], "")


async def test_an_older_version_takes_no_roster_decision(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"]))
    similar = [{**SARA, "family_name": "Exampel J.", "birth_year": 2016}]
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=similar))
    await saved(client, charity, staff, next_version(second, round_["id"], members=[]))
    path = f"/assessments/{second['id']}/members/{second['members'][0]['id']}/resolve"
    _refused(await _post(client, charity, staff, path, {"action": "create"}), 409, "stale_version")


async def test_the_same_person_twice_in_one_roster_is_one_person(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[dict(SARA), dict(SARA)]))
    made, twice = first["members"]
    assert (made["match_status"], twice["match_status"]) == ("created", "review")
    assert twice["candidate_ids"] == [made["beneficiary_id"]]
    named = [{**SARA, "beneficiary_id": made["beneficiary_id"]}, dict(SARA)]
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=named))
    assert [m["match_status"] for m in second["members"]] == ["linked", "review"]
    assert await Beneficiary.objects.filter(charity=charity).acount() == 1


async def test_names_in_other_scripts_are_compared_letter_by_letter(client, charity, staff):
    """Folded to a–z every one of these names is empty, and any two sisters would be the same person."""
    round_ = await make_round(client, charity, staff)
    sisters = [
        {"given_name": "سارة", "family_name": "مثال", "birth_year": 2014, "relation": "child"},
        {"given_name": "Анна", "family_name": "Пример", "birth_year": 2011, "relation": "child"},
    ]
    first = await saved(client, charity, staff, form(round_["id"], members=sisters))
    rows = [
        {**sisters[0], "given_name": "مريم", "birth_year": 2016},
        sisters[0],
        {**sisters[1], "given_name": "АННА"},
    ]
    second = await saved(client, charity, staff, next_version(first, round_["id"], members=rows))
    assert [m["match_status"] for m in second["members"]] == ["created", "linked", "linked"]
    assert second["members"][1]["beneficiary_id"] == first["members"][0]["beneficiary_id"]
    assert await Beneficiary.objects.filter(charity=charity).acount() == 3


async def test_a_person_opened_from_the_roster_has_an_estimated_age(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"], members=[dict(ADAM)]))
    path = f"/beneficiaries/{made['members'][0]['beneficiary_id']}"
    person = await read(client, charity, staff, path)
    assert (person["date_of_birth"], person["birth_year"], person["age_estimated"]) == (None, 2018, True)
    assert person["age"] == date.today().year - 2018
    await Beneficiary.objects.filter(charity=charity).aupdate(date_of_birth=date(2018, 3, 1))
    assert (await read(client, charity, staff, path))["age_estimated"] is False


async def test_a_removed_person_puts_the_row_back_in_review(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[dict(SARA)]))
    [row] = first["members"]
    gone = await client.delete(url(charity, f"/beneficiaries/{row['beneficiary_id']}"), headers=auth_headers(staff))
    assert gone.status_code == 204
    detail = await read(client, charity, staff, f"/assessments/{first['id']}")
    assert (detail["members"][0]["match_status"], detail["members"][0]["beneficiary_id"]) == ("review", None)
    assert detail["review_count"] == 1


# ── households that look alike ──


async def test_the_same_head_and_phone_is_the_same_household(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[]))
    same = form(round_["id"], household=_home("mary  EXAMPLE", "0555 000 0001"), members=[])
    again = await saved(client, charity, staff, same)
    assert (again["household"]["id"], again["version"]) == (first["household"]["id"], 2)


async def test_a_household_like_a_known_one_is_flagged(client, charity, other_charity, staff, collector):
    round_ = await make_round(client, charity, staff)
    first = await saved(client, charity, staff, form(round_["id"], members=[]))
    known = {"id": first["household"]["id"], "code": first["household"]["code"]}
    assert first["possible_duplicates"] == []
    # Another organization's household is never named.
    await BeneficiaryHousehold.objects.acreate(charity=other_charity, head_name="Mary Example", phone=PHONE)
    results = {}
    for name, home in {
        "same phone": _home("Marie Exampel", PHONE),
        "same head": _home("MARY EXAMPLE", "", "north"),
        "elsewhere": _home("Mary Example", "", "South"),
    }.items():
        results[name] = await saved(client, charity, staff, form(round_["id"], household=home, members=[]))
    assert {name: row["possible_duplicates"] for name, row in results.items()} == {
        "same phone": [known], "same head": [known], "elsewhere": [],
    }  # fmt: skip
    waiting = await read(client, charity, staff, "/assessments", needs_review=True)
    assert {row["id"] for row in waiting["results"]} == {results["same phone"]["id"], results["same head"]["id"]}
    [synced] = await _sync(client, charity, collector, form(round_["id"], household=_home("Ruth", PHONE), members=[]))
    assert (synced["status"], synced["warning"]) == ("created", "possible_duplicate_household")


# ── the phone ──


async def test_a_form_sent_twice_from_a_phone_is_one_assessment(client, charity, staff, collector):
    round_ = await make_round(client, charity, staff)
    item = {**form(round_["id"]), "client_uuid": str(uuid.uuid4())}
    good, bad = await _sync(client, charity, collector, item, form(round_["id"], housing_type="castle"))
    assert (good["status"], bad["status"], bad["error"]) == (
        "created", "rejected", "error.assessments.invalid_choice",
    )  # fmt: skip
    [again] = await _sync(client, charity, collector, item)
    assert (again["status"], again["id"]) == ("duplicate", good["id"])
    one = await HouseholdAssessment.objects.aget(charity=charity)
    assert (one.source, one.collector_id) == ("field", collector.id)


async def test_one_failing_form_never_fails_the_others(client, charity, staff, collector, monkeypatch):
    failures = {
        "Broken": RuntimeError("a bug"),
        "Busy": OperationalError("database is busy"),
        "Unscanned": HTTPException(status_code=503, detail="error.uploads.scan_unavailable"),
    }
    real = services.save_assessment_sync

    def flaky(charity_, user, data, **kwargs):
        if failure := failures.get(data["household"]["head_name"]):
            raise failure
        return real(charity_, user, data, **kwargs)

    monkeypatch.setattr(services, "save_assessment_sync", flaky)
    round_ = await make_round(client, charity, staff)
    items = [form(round_["id"], household=_home(head), members=[]) for head in (*failures, "Fine")]
    assert [(r["status"], r.get("error")) for r in await _sync(client, charity, collector, *items)] == [
        ("rejected", "error.assessments.sync_failed"),
        ("retry", "error.assessments.sync_retry"),
        ("retry", "error.uploads.scan_unavailable"),
        ("created", None),
    ]


# ── the needs map ──


async def test_the_needs_map_counts_and_lists_per_need(client, charity, staff, viewer):
    round_ = await make_round(client, charity, staff, targets={"mothers_livelihood": 10})
    await saved(client, charity, staff, form(round_["id"]))
    father = {**MARY, "given_name": "John", "gender": "male"}
    second = form(
        round_["id"], household=_home("John Other", "+90 555 000 00 02"), head_gender="male", mother_needs=[],
        head_relation_to_children="father", interventions=["livelihood"], members=[father],
    )  # fmt: skip
    await saved(client, charity, staff, second)
    needs = {
        n["key"]: n
        for n in (await read(client, charity, staff, "/assessments/needs", round_id=round_["id"]))["filters"]
    }
    assert needs["children_support"]["count"] == 2
    assert (needs["mothers_livelihood"]["count"], needs["mothers_livelihood"]["target"]) == (1, 10)
    assert (needs["monthly_food"]["households"], needs["livelihood"]["households"]) == (1, 1)
    assert {row["name"] for row in needs["children_support"]["by_region"]} == {"Riverside"}
    named = await read(client, charity, staff, "/assessments/needs/mothers_livelihood")
    assert "Mary" in named["results"][0]["people"][0]["name"]
    masked = await read(client, charity, viewer, "/assessments/needs/mothers_livelihood")
    assert masked["names_hidden"] is True and masked["results"][0]["people"][0]["name"] == ""
    unknown = await client.get(url(charity, "/assessments/needs/everyone"), headers=auth_headers(staff))
    assert unknown.status_code == 404


async def test_the_history_keeps_no_answer(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    await saved(client, charity, staff, form(round_["id"]))
    rows = [
        r async for r in ChangeLog.objects.filter(charity=charity, model_label__startswith="assessments.")
        if r.model_label != "assessments.AssessmentRound"
    ]  # fmt: skip
    assert rows
    kept = str([[r.object_repr, r.changes, r.snapshot] for r in rows])
    for secret in ("Sara", "Exampleland", "TEST-0056", "residence_permit", "The flat is damp", "under_5000",
                   "some_difficulty", "2015"):  # fmt: skip
        assert secret not in kept, secret
