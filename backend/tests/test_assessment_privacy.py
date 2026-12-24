"""Who reads which part of a household assessment: the sensitive level and the three special groups (identity, health,
protection), the log of every opening, and what an export or the household's history gives away."""

import csv
import io

import pytest
from asgiref.sync import sync_to_async

from apps.assessments.models import AssessmentAccessLog
from apps.rbac.models import Role
from tests.assessment_forms import SIGNATURE, form, make_round, read, saved, url
from tests.child_files import staff_with
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

VIEW = "assessments.view"
SPECIAL = ("assessments.view_identity", "assessments.view_health", "assessments.view_protection")
DOCUMENT = "TEST-0056"


@pytest.fixture
def staff(charity, make_user):
    return staff_with(
        charity, make_user, "staff@example.org", VIEW, "assessments.collect", "assessments.manage",
        "assessments.view_sensitive", "assessments.export_sensitive", *SPECIAL, unlocked=False,
    )  # fmt: skip


@pytest.fixture
def person_with(charity, make_user):
    async def make(name: str, *codenames: str):
        return await sync_to_async(staff_with)(
            charity, make_user, f"{name}@example.org", VIEW, *codenames, unlocked=False
        )

    return make


async def _get(client, charity, user, path: str, **params):
    return await client.get(url(charity, path), params=params, headers=auth_headers(user))


async def test_a_plain_reader_sees_neither_answers_nor_names(client, charity, staff, person_with):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"], protection_concern=True))
    plain = await person_with("plain")
    seen = await read(client, charity, plain, f"/assessments/{made['id']}")
    assert set(seen["hidden"]) == {"sensitive", "identity", "health", "protection"}
    for field in ("head_full_name", "observation", "origin_country", "legal_status", "document_number",
                  "chronic_illness", "wg_walking"):  # fmt: skip
        assert seen[field] == "", field
    assert seen["income_sources"] == [] and seen["protection_concern"] is False
    assert all(m["given_name"] == "" and m["birth_year"] is None for m in seen["members"])
    assert seen["interventions"] == ["orphan_sponsorship", "monthly_food", "winter_kit"]
    [row] = (await read(client, charity, plain, "/assessments"))["results"]
    assert row["head_full_name"] == ""
    # A search that finds a hidden name would confirm it.
    assert (await read(client, charity, plain, "/assessments", q="Example"))["count"] == 0
    assert (await read(client, charity, staff, "/assessments", q="Example"))["count"] == 1
    assert not await AssessmentAccessLog.objects.filter(user=plain).aexists()


@pytest.mark.parametrize("group", ["identity", "health", "protection"])
async def test_each_special_group_opens_alone_and_is_logged(client, charity, staff, person_with, group):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"], protection_concern=True))
    reader = await person_with(group, f"assessments.view_{group}")
    seen = await read(client, charity, reader, f"/assessments/{made['id']}")
    shown = {
        "identity": seen["legal_status"] == "residence_permit" and seen["origin_country"] == "Exampleland",
        "health": seen["chronic_illness"] == "yes" and seen["wg_walking"] == "some_difficulty",
        "protection": seen["protection_concern"] is True,
    }
    assert shown == {name: name == group for name in shown}
    assert group not in seen["hidden"] and "sensitive" in seen["hidden"]
    log = await AssessmentAccessLog.objects.aget(user=reader, action="view_special")
    assert (log.groups, log.code) == ([group], "HHA-001")


async def test_the_whole_document_number_takes_a_logged_reveal(client, charity, staff, person_with):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"]))
    identity = await person_with("identity", SPECIAL[0])
    others = await person_with("others", *SPECIAL[1:], "assessments.view_sensitive")
    masked = (await read(client, charity, identity, f"/assessments/{made['id']}"))["document_number"]
    assert masked != DOCUMENT and masked.endswith("56")
    reveal, body = url(charity, f"/assessments/{made['id']}/reveal-document"), {"reason": "Document check"}
    assert (await client.post(reveal, json=body, headers=auth_headers(others))).status_code == 403
    assert (await client.post(reveal, json={}, headers=auth_headers(identity))).status_code == 422
    assert not await AssessmentAccessLog.objects.filter(action="reveal_document").aexists()
    shown = await client.post(reveal, json=body, headers=auth_headers(identity))
    assert (shown.status_code, shown.json()["document_number"]) == (200, DOCUMENT)
    log = await AssessmentAccessLog.objects.aget(action="reveal_document")
    assert (log.user_id, log.groups, log.reason) == (identity.id, ["identity"], "Document check")


async def test_the_protection_filter_belongs_to_the_protection_group(client, charity, staff, person_with):
    round_ = await make_round(client, charity, staff)
    await saved(client, charity, staff, form(round_["id"], protection_concern=True))
    other = {"head_name": "Ruth Other", "phone": "+90 555 000 00 02"}
    await saved(client, charity, staff, form(round_["id"], household=other, members=[]))
    health = await person_with("health", "assessments.view_health")
    # Not narrowed: a shorter list would name the household.
    assert (await read(client, charity, health, "/assessments", protection_concern=True))["count"] == 2
    assert not await AssessmentAccessLog.objects.filter(action="filter_protection").aexists()
    assert (await read(client, charity, staff, "/assessments", protection_concern=True))["count"] == 1
    log = await AssessmentAccessLog.objects.aget(action="filter_protection")
    assert (log.groups, log.row_count, log.assessment_id) == (["protection"], 1, None)
    export = {"format": "csv", "protection_concern": True}
    refused = await _get(client, charity, staff, "/assessments/export", **export)
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.assessments.reason_required")
    allowed = await _get(client, charity, staff, "/assessments/export", **export, reason="Protection follow-up")
    assert allowed.status_code == 200
    assert await AssessmentAccessLog.objects.filter(reason="Protection follow-up").aexists()


async def test_an_export_carries_what_the_person_sees_and_no_more(client, charity, staff, person_with):
    round_ = await make_round(client, charity, staff)
    await saved(client, charity, staff, form(round_["id"]))

    async def export(user, **params) -> tuple[set, str]:
        answer = await _get(client, charity, user, "/assessments/export", format="csv", **params)
        assert answer.status_code == 200, answer.text
        text = answer.content.decode("utf-8-sig")
        return set(next(csv.reader(io.StringIO(text)))), text

    header, text = await export(staff)
    assert "interventions" in header and not {"head_full_name", "origin_country", "chronic_illness"} & header
    assert "Mary" not in text and DOCUMENT not in text
    whole = {"include_sensitive": True}
    assert (await _get(client, charity, staff, "/assessments/export", format="csv", **whole)).status_code == 400
    header, text = await export(staff, **whole, reason="Project report")
    assert "Mary Example" in text and "Exampleland" in text and DOCUMENT not in text
    partial = await person_with(
        "partial", "assessments.manage", "assessments.view_sensitive", "assessments.export_sensitive",
        "assessments.view_health",
    )  # fmt: skip
    header, _ = await export(partial, **whole, reason="Project report")
    assert {"head_full_name", "chronic_illness"} <= header
    assert not {"origin_country", "legal_status", "protection_concern"} & header
    log = await AssessmentAccessLog.objects.aget(user=partial, action="export_sensitive")
    assert (log.groups, log.row_count, log.reason) == (["health"], 1, "Project report")
    manager = await person_with("manager", "assessments.manage", "assessments.view_sensitive")
    refused = await _get(client, charity, manager, "/assessments/export", format="csv", **whole, reason="Report")
    assert refused.status_code == 403


async def test_a_signature_opens_only_for_sensitive_readers(client, charity, staff, person_with):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"], consent_signature_data=SIGNATURE))
    plain, sensitive = await person_with("plain"), await person_with("sensitive", "assessments.view_sensitive")
    path = f"/assessments/{made['id']}"
    assert (await read(client, charity, plain, path))["consent_signature_url"] == ""
    link = (await read(client, charity, sensitive, path))["consent_signature_url"]
    assert (await client.get(link, headers=auth_headers(sensitive))).status_code == 200


async def test_the_household_page_shows_a_summary_and_only_the_detail_is_logged(client, charity, staff):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"]))
    home = made["household"]["id"]
    latest = (await read(client, charity, staff, f"/assessments/households/{home}"))["latest"]
    assert (latest["code"], latest["member_count"]) == ("HHA-001", 3)
    assert "origin_country" not in latest and "members" not in latest
    assert not await AssessmentAccessLog.objects.filter(charity=charity).aexists()
    await read(client, charity, staff, f"/assessments/{made['id']}")
    log = await AssessmentAccessLog.objects.aget(action="view_special")
    gone = await client.delete(url(charity, f"/assessments/{made['id']}"), headers=auth_headers(staff))
    assert gone.status_code == 204
    # The log outlives the record it is about.
    await log.arefresh_from_db()
    assert (log.assessment_id, str(log.household_id), log.code) == (None, home, "HHA-001")


async def test_a_households_history_shows_assessments_only_to_their_readers(
    client, charity, staff, person_with, make_user
):
    round_ = await make_round(client, charity, staff)
    made = await saved(client, charity, staff, form(round_["id"]))
    params = {"root_model": "beneficiaries.BeneficiaryHousehold", "root_id": made["household"]["id"]}
    register = await sync_to_async(staff_with)(
        charity, make_user, "register@example.org", "beneficiaries.view", unlocked=False
    )
    models = {row["model"] for row in (await read(client, charity, register, "/history", **params))["results"]}
    assert models and not {m for m in models if m.startswith("assessments.")}
    both = await person_with("both", "beneficiaries.view")
    models = {row["model"] for row in (await read(client, charity, both, "/history", **params))["results"]}
    assert "assessments.HouseholdAssessment" in models


def test_no_ready_made_role_but_the_owners_opens_a_special_group(charity):
    narrow = {*SPECIAL, "assessments.export_sensitive"}
    for role in Role.objects.filter(charity=charity, is_system=True):
        held = narrow & set(role.permissions.values_list("codename", flat=True))
        assert held == (narrow if role.name == "Owner" else set()), role.name
