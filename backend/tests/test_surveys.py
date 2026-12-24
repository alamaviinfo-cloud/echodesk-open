"""Building surveys: who may, versions, opening and closing, and what results, tables and exports show to whom."""

import csv
import io
from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.core.management import call_command
from django.utils import timezone
from openpyxl import load_workbook

from apps.surveys.models import Survey, SurveyResponse
from apps.tenants.models import Membership
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.survey_helpers import ANSWERS, answer_body, form, new_survey, question, survey_url
from tests.task_helpers import url

pytestmark = pytest.mark.django_db(transaction=True)

NEW = {"title": {"en": "Satisfaction"}, "purpose": "satisfaction", "languages": ["en"], "template": "satisfaction"}


async def store(client, charity, survey, user, extra: dict | None = None, **answers) -> str:
    body = await sync_to_async(answer_body)(survey, answers={**ANSWERS, **answers}, **(extra or {}))
    stored = await client.post(survey_url(charity, survey, "/responses"), json=body, headers=auth_headers(user))
    assert stored.status_code == 201, stored.text
    return stored.json()["id"]


# ── who may build and read ──


async def test_building_needs_manage_and_reading_needs_view(client, charity, owner_user, make_user):
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "surveys.view")
    member = await sync_to_async(member_with)(charity, make_user, "member@example.org")
    assert (await client.post(survey_url(charity), json=NEW)).status_code == 401
    assert (await client.post(survey_url(charity), json=NEW, headers=auth_headers(viewer))).status_code == 403
    created = await client.post(survey_url(charity), json=NEW, headers=auth_headers(owner_user))
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "draft" and created.json()["public_token"]
    survey = await Survey.objects.aget(id=created.json()["id"])

    assert (await client.get(survey_url(charity, survey), headers=auth_headers(member))).status_code == 403
    seen = await client.get(survey_url(charity, survey), headers=auth_headers(viewer))
    # The public link is a key: someone who may only read does not get it.
    assert seen.status_code == 200 and seen.json()["public_token"] == ""
    for method, suffix in (("PATCH", ""), ("DELETE", ""), ("POST", "/open"), ("POST", "/close"),
                           ("POST", "/regenerate-token"), ("POST", "/duplicate"), ("GET", "/export")):  # fmt: skip
        body = {"json": {}} if method == "PATCH" else {}
        answer = await client.request(method, survey_url(charity, survey, suffix), headers=auth_headers(viewer), **body)
        assert answer.status_code == 403, suffix


async def test_the_module_switch_closes_surveys(client, charity, owner_user):
    await sync_to_async(switch_modules)(charity, surveys=False)
    answer = await client.get(survey_url(charity), headers=auth_headers(owner_user))
    assert (answer.status_code, answer.json()["detail"]) == (403, "error.platform.module_disabled")


async def test_another_organizations_survey_and_people_are_unknown(client, charity, other_charity, owner_user):
    other_owner = (await Membership.objects.select_related("user").aget(charity=other_charity, is_owner=True)).user
    foreign = await sync_to_async(new_survey)(other_charity, other_owner)
    for suffix in ("", "/results", "/responses", "/collect", "/export"):
        answer = await client.get(survey_url(charity, foreign, suffix), headers=auth_headers(owner_user))
        assert answer.status_code == 404, suffix
    own = await sync_to_async(new_survey)(charity, owner_user)
    collector = {"collector_ids": [str(other_owner.id)]}
    refused = await client.patch(survey_url(charity, own), json=collector, headers=auth_headers(owner_user))
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.isolation.invalid_reference")
    filtered = survey_url(charity, own, f"/results?collector_id={other_owner.id}")
    assert (await client.get(filtered, headers=auth_headers(owner_user))).status_code == 400


# ── versions, opening, closing ──


async def test_a_draft_is_edited_in_place_and_an_opened_survey_gets_a_new_version(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, status="draft")
    headers = auth_headers(owner_user)
    path = survey_url(charity, survey, "/definition")

    async def save(document) -> dict:
        saved = await client.put(path, json={"definition": document}, headers=headers)
        return saved.json()

    document = form()
    document["sections"][0]["questions"][0]["text"]["en"] = "First wording"
    assert (await save(document))["version"]["number"] == 1
    assert (await client.post(survey_url(charity, survey, "/open"), headers=headers)).json()["status"] == "open"
    response_id = await store(client, charity, survey, owner_user)

    document["sections"][0]["questions"][0]["text"]["en"] = "Second wording"
    saved = await save(document)
    assert [(v["number"], v["response_count"]) for v in saved["versions"]] == [(2, 0), (1, 1)]
    # An answer is read with the questions it was given.
    detail = (await client.get(survey_url(charity, survey, f"/responses/{response_id}"), headers=headers)).json()
    assert detail["definition"]["sections"][0]["questions"][0]["text"]["en"] == "First wording"

    # A key keeps its meaning across versions, and a refusal names the question.
    document["sections"][0]["questions"][4]["scale_max"] = 10
    assert await save(document) == {"detail": "error.surveys.key_meaning_changed", "question_key": "q_rating"}


async def test_opening_needs_a_way_to_answer_and_a_public_survey_takes_no_photos(client, charity, owner_user):
    headers = auth_headers(owner_user)
    survey = await sync_to_async(new_survey)(charity, owner_user, status="draft", field_enabled=False)
    refused = await client.post(survey_url(charity, survey, "/open"), headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.surveys.no_mode")
    photos = await sync_to_async(new_survey)(charity, owner_user, question("q_photo", "photo"), status="draft")
    refused = await client.patch(survey_url(charity, photos), json={"public_enabled": True}, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.surveys.media_not_public")


# ── sensitive answers ──


async def test_sensitive_answers_need_their_permission_everywhere(client, charity, owner_user, make_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    response_id = await store(client, charity, survey, owner_user, q_faith="b")
    manager = await sync_to_async(member_with)(
        charity, make_user, "manager@example.org", "surveys.view", "surveys.manage"
    )
    reader = await sync_to_async(member_with)(
        charity, make_user, "reader@example.org", "surveys.view", "surveys.manage", "surveys.view_sensitive"
    )
    paths = [survey_url(charity, survey, s) for s in (f"/responses/{response_id}", "/responses", "/results")]
    exports = [survey_url(charity, survey, f"/export?format={kind}") for kind in ("csv", "xlsx")]
    for path in (*paths, exports[0]):
        text = (await client.get(path, headers=auth_headers(manager))).text
        assert "Private comment" not in text and "Mary" not in text, path
        text = (await client.get(path, headers=auth_headers(reader))).text
        assert "Private comment" in text and "Mary" in text, path

    detail = (await client.get(paths[0], headers=auth_headers(manager))).json()["answers"]
    assert detail["q_faith"] == detail["q_comment"] == {"hidden": True} and detail["q_rating"] == 4
    results = (await client.get(paths[2], headers=auth_headers(manager))).json()["questions"]
    shown = {row["key"]: row for row in results}
    # The count is known, the choice is not.
    assert shown["q_faith"]["hidden"] and shown["q_faith"]["answered"] == 1 and not shown["q_faith"].get("options")

    def headers_of(content: bytes) -> str:
        return str([cell.value for cell in load_workbook(io.BytesIO(content)).active[1]])

    for user, there in ((manager, False), (reader, True)):
        content = (await client.get(exports[1], headers=auth_headers(user))).content
        assert ("q_faith" in headers_of(content)) is there and "q_rating" in headers_of(content)


async def test_a_question_marked_later_does_not_open_older_sensitive_answers(client, charity, owner_user, make_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    await store(client, charity, survey, owner_user, q_faith="b")
    document = form()
    document["sections"][0]["questions"][6]["sensitive"] = False
    saved = await client.put(
        survey_url(charity, survey, "/definition"), json={"definition": document}, headers=auth_headers(owner_user)
    )
    assert saved.status_code == 200
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "surveys.view")
    results = (await client.get(survey_url(charity, survey, "/results"), headers=auth_headers(viewer))).json()
    faith = next(row for row in results["questions"] if row["key"] == "q_faith")
    assert sum(option["count"] for option in faith["options"]) == 0


# ── results and export ──


async def test_results_count_by_question_and_by_filter(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    await store(client, charity, survey, owner_user, q_rating=5, q_needs=["food", "health"])
    await store(client, charity, survey, owner_user, q_rating=3)
    await store(client, charity, survey, owner_user, extra={"location_label": "Sampletown"}, q_rating=4)
    headers = auth_headers(owner_user)
    results = (await client.get(survey_url(charity, survey, "/results"), headers=headers)).json()
    by_key = {row["key"]: row for row in results["questions"]}
    assert results["total"] == results["by_channel"]["field"] == 3
    assert (by_key["q_rating"]["stats"]["mean"], by_key["q_rating"]["stats"]["median"]) == (4.0, 4)
    assert [row["count"] for row in by_key["q_rating"]["distribution"]] == [0, 0, 1, 1, 1]
    assert {row["value"]: row["count"] for row in by_key["q_needs"]["options"]} == {"food": 3, "health": 1}
    one = await client.get(survey_url(charity, survey, "/results?location=Sampletown"), headers=headers)
    assert one.json()["total"] == 1
    page = (await client.get(survey_url(charity, survey, "/responses?limit=2"), headers=headers)).json()
    assert page["total"] == 3 and len(page["items"]) == 2


async def test_exports_never_carry_a_formula(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    await store(client, charity, survey, owner_user, q_comment='=HYPERLINK("https://example.org","open")')
    headers = auth_headers(owner_user)
    answer = await client.get(survey_url(charity, survey, "/export?format=csv"), headers=headers)
    rows = list(csv.reader(io.StringIO(answer.content.decode("utf-8-sig"))))
    column = next(i for i, title in enumerate(rows[0]) if "q_comment" in title)
    assert rows[1][column].startswith("'=")
    answer = await client.get(survey_url(charity, survey, "/export?format=xlsx"), headers=headers)
    sheet = load_workbook(io.BytesIO(answer.content)).active
    assert all(cell.data_type != "f" for row in sheet.iter_rows() for cell in row)


# ── deletion and retention ──


async def test_deleting_an_answer_and_a_survey(client, charity, owner_user, make_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    path = survey_url(charity, survey, f"/responses/{await store(client, charity, survey, owner_user)}")
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "surveys.view")
    assert (await client.delete(path, headers=auth_headers(viewer))).status_code == 403
    assert (await client.delete(path, headers=auth_headers(owner_user))).status_code == 204
    await store(client, charity, survey, owner_user)
    assert (await client.delete(survey_url(charity, survey), headers=auth_headers(owner_user))).status_code == 204
    assert not await Survey.objects.aexists() and not await SurveyResponse.objects.aexists()


async def test_answers_go_after_the_surveys_retention_period(client, charity, owner_user):
    limited = await sync_to_async(new_survey)(charity, owner_user, retention_days=30)
    unlimited = await sync_to_async(new_survey)(charity, owner_user)
    old = await store(client, charity, limited, owner_user)
    kept = [await store(client, charity, survey, owner_user) for survey in (limited, unlimited)]
    long_ago = timezone.now() - timedelta(days=31)
    await SurveyResponse.objects.filter(id__in=[old, kept[1]]).aupdate(received_at=long_ago)
    await sync_to_async(call_command)("surveys_tick", verbosity=0)
    assert {str(pk) async for pk in SurveyResponse.objects.values_list("id", flat=True)} == set(kept)


async def test_answers_on_a_persons_record_leave_the_sensitive_ones_out(client, charity, owner_user, make_user):
    from tests.child_files import new_household

    household = await sync_to_async(new_household)(charity)
    survey = await sync_to_async(new_survey)(charity, owner_user, link_beneficiary=True)
    await store(client, charity, survey, owner_user, extra={"household_id": str(household.id)})
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "surveys.view")
    path = url(charity, f"/survey-responses?household_id={household.id}")
    found = (await client.get(path, headers=auth_headers(viewer))).json()
    assert found["total"] == 1
    assert [row["key"] for row in found["items"][0]["preview"]] == ["q_has_children", "q_needs", "q_rating"]
