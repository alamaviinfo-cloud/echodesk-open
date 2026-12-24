"""Answering a survey: collectors in the field, the offline queue, internal and anonymous answers, photos, and the
public link with its limits."""

import uuid
from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from api.surveys import security
from apps.history.models import ChangeLog
from apps.rbac.models import Role, RoleAssignment
from apps.surveys.models import DevicePreference, Survey, SurveyCollector, SurveyMedia, SurveyResponse
from apps.tenants.models import Membership
from tests.child_files import new_household
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules
from tests.survey_helpers import ANSWERS, answer_body, new_survey, question, survey_url
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def _fresh_limits(monkeypatch):
    cache.clear()
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 0)
    yield
    cache.clear()


async def send(client, charity, survey, user, **extra):
    body = await sync_to_async(answer_body)(survey, **extra)
    return await client.post(survey_url(charity, survey, "/responses"), json=body, headers=auth_headers(user))


def said(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"].removeprefix("error.surveys.")


# ── in the field ──


async def test_only_named_collectors_collect(client, charity, owner_user, make_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    collector = await sync_to_async(member_with)(charity, make_user, "collector@example.org", "surveys.collect")
    assert said(await send(client, charity, survey, collector)) == (403, "not_allowed")
    assert (
        await client.get(survey_url(charity, survey, "/collect"), headers=auth_headers(collector))
    ).status_code == 403
    await SurveyCollector.objects.acreate(survey=survey, user=collector)
    mine = (await client.get(survey_url(charity, suffix="/mine"), headers=auth_headers(collector))).json()
    assert [(row["id"], row["modes"]) for row in mine["surveys"]] == [(str(survey.id), ["field"])]
    stored = await send(client, charity, survey, collector)
    assert stored.status_code == 201 and stored.json()["duplicate"] is False
    response = await SurveyResponse.objects.aget()
    assert (response.channel, response.collector_id, response.respondent_id) == ("field", collector.id, None)
    # Named, but the permission is gone.
    named_only = await sync_to_async(member_with)(charity, make_user, "former@example.org")
    await SurveyCollector.objects.acreate(survey=survey, user=named_only)
    assert said(await send(client, charity, survey, named_only)) == (403, "not_allowed")


async def test_a_person_marks_only_their_own_device_as_shared(client, charity, other_charity, owner_user, make_user):
    member = await sync_to_async(member_with)(charity, make_user, "member@example.org")
    path = survey_url(charity, suffix="/device")

    async def shared(user) -> bool:
        answer = await client.get(survey_url(charity, suffix="/mine"), headers=auth_headers(user))
        return answer.json()["device"]["shared"]

    assert not await shared(member)
    for value in (True, True):
        assert (await client.put(path, json={"shared": value}, headers=auth_headers(member))).status_code == 200
    assert await shared(member) and not await shared(owner_user)
    assert await DevicePreference.objects.acount() == 1
    elsewhere = survey_url(other_charity, suffix="/device")
    assert (await client.put(elsewhere, json={"shared": True}, headers=auth_headers(member))).status_code == 403


async def test_the_same_device_key_stores_one_answer_and_tells_only_its_sender(client, charity, owner_user, make_user):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    key = str(uuid.uuid4())
    first = await send(client, charity, survey, owner_user, client_uuid=key)
    again = await send(client, charity, survey, owner_user, client_uuid=key)
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json() == {**first.json(), "duplicate": True}
    other = await sync_to_async(member_with)(charity, make_user, "manager@example.org", "surveys.manage")
    assert said(await send(client, charity, survey, other, client_uuid=key)) == (409, "duplicate_key")
    assert await SurveyResponse.objects.acount() == 1


async def test_the_offline_queue_takes_each_answer_on_its_own(client, charity, other_charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, link_beneficiary=True)
    foreign = await sync_to_async(new_household)(other_charity)
    items = [
        {**await sync_to_async(answer_body)(survey, **extra), "survey_id": str(survey.id)}
        for extra in ({}, {"answers": {"q_name": ""}}, {"household_id": str(foreign.id)}, {})
    ]
    items[3]["survey_id"] = str(uuid.uuid4())

    async def sync(*rows) -> list[dict]:
        path = survey_url(charity, suffix="/sync")
        answer = await client.post(path, json={"responses": list(rows)}, headers=auth_headers(owner_user))
        assert answer.status_code == 200, answer.text
        return answer.json()["results"]

    good, incomplete, elsewhere, unknown = await sync(*items)
    assert good["status"] == "created"
    assert (incomplete["error"], incomplete["question_key"]) == ("error.surveys.answer_required", "q_name")
    assert (elsewhere["status"], elsewhere["error"]) == ("rejected", "error.isolation.invalid_reference")
    assert (unknown["status"], unknown["error"]) == ("rejected", "error.surveys.not_found")
    [replayed] = await sync(items[0])
    assert (replayed["status"], replayed["response_id"]) == ("duplicate", good["response_id"])
    assert await SurveyResponse.objects.acount() == 1


async def test_an_answer_from_before_the_close_still_counts_for_a_while(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, internal_enabled=True)

    async def closed_since(closed_at, filled_at, channel="field") -> int:
        await Survey.objects.filter(id=survey.id).aupdate(status="closed", closed_at=closed_at)
        answer = await send(client, charity, survey, owner_user, submitted_at=filled_at.isoformat(), channel=channel)
        return answer.status_code

    now, hour, month = timezone.now(), timedelta(hours=1), timedelta(days=31)
    assert await closed_since(now, now - hour) == 201
    assert await closed_since(now - 2 * hour, now - hour) == 409
    assert await closed_since(now, now - month) == 409  # too old to be taken
    assert await closed_since(now, now - hour, channel="internal") == 409  # only the field works offline
    await Survey.objects.filter(id=survey.id).aupdate(status="draft", closed_at=None)
    assert said(await send(client, charity, survey, owner_user)) == (409, "closed")


async def test_linking_a_household_needs_the_switch_and_the_right_to_look_people_up(
    client, charity, owner_user, make_user
):
    survey = await sync_to_async(new_survey)(charity, owner_user)
    household = await sync_to_async(new_household)(charity)
    collector = await sync_to_async(member_with)(charity, make_user, "collector@example.org", "surveys.collect")
    registrar = await sync_to_async(member_with)(
        charity, make_user, "registrar@example.org", "surveys.collect", "beneficiaries.view"
    )
    for user in (collector, registrar):
        await SurveyCollector.objects.acreate(survey=survey, user=user)
    link = {"household_id": str(household.id)}
    assert said(await send(client, charity, survey, registrar, **link)) == (403, "not_allowed")
    await Survey.objects.filter(id=survey.id).aupdate(link_beneficiary=True)
    assert said(await send(client, charity, survey, collector, **link)) == (403, "not_allowed")
    assert (await send(client, charity, survey, registrar, **link)).status_code == 201
    assert (await SurveyResponse.objects.aget()).household_id == household.id


# ── internal surveys ──


async def test_an_anonymous_internal_survey_asks_its_audience_once_and_forgets_who(
    client, charity, owner_user, make_user
):
    role = await Role.objects.acreate(charity=charity, name="Field team", hierarchy_level=5)
    survey = await sync_to_async(new_survey)(
        charity, owner_user, internal_enabled=True, one_response_per_person=True, anonymous=True,
        audience_role_ids=[str(role.id)],
    )  # fmt: skip
    inside = await sync_to_async(member_with)(charity, make_user, "inside@example.org")
    membership = await Membership.objects.aget(user=inside, charity=charity)
    await RoleAssignment.objects.acreate(membership=membership, role=role)
    outside = await sync_to_async(member_with)(charity, make_user, "outside@example.org")

    assert said(await send(client, charity, survey, outside, channel="internal")) == (403, "not_allowed")
    assert (await send(client, charity, survey, inside, channel="internal")).status_code == 201
    response = await SurveyResponse.objects.aget()
    assert response.respondent_id is None and response.collector_id is None
    assert response.respondent_key_hash and str(inside.id) not in response.respondent_key_hash
    logs = [row async for row in ChangeLog.objects.filter(object_id=response.id)]
    assert logs and all(row.actor_id is None for row in logs)
    assert said(await send(client, charity, survey, inside, channel="internal")) == (409, "already_answered")
    mine = (await client.get(survey_url(charity, suffix="/mine"), headers=auth_headers(inside))).json()
    assert mine["surveys"][0]["answered"] is True


# ── photos ──


async def test_a_photo_is_uploaded_once_attached_by_its_uploader_and_opened_by_right(
    client, charity, owner_user, make_user
):
    photo = question("q_photo", "photo", sensitive=True)
    survey = await sync_to_async(new_survey)(charity, owner_user, photo)
    path = survey_url(charity, survey, "/media")

    async def upload(user, key, question_key="q_photo"):
        return await client.post(
            path, data={"client_media_id": key, "question_key": question_key},
            files={"file": ("home.png", PNG, "image/png")}, headers=auth_headers(user),
        )  # fmt: skip

    member = await sync_to_async(member_with)(charity, make_user, "member@example.org", "surveys.view")
    key = str(uuid.uuid4())
    assert said(await upload(member, key)) == (403, "not_allowed")
    assert said(await upload(owner_user, key, "q_name")) == (400, "invalid_answer")
    first, again = await upload(owner_user, key), await upload(owner_user, key)
    assert (first.status_code, again.status_code) == (201, 200)
    media = {"media_id": first.json()["media_id"]}
    assert again.json()["media_id"] == media["media_id"]

    manager = await sync_to_async(member_with)(
        charity, make_user, "manager@example.org", "surveys.view", "surveys.manage"
    )
    stolen = await send(client, charity, survey, manager, answers={**ANSWERS, "q_photo": media})
    assert said(stolen) == (400, "media_missing")
    stored = await send(client, charity, survey, owner_user, answers={**ANSWERS, "q_photo": media})
    assert stored.status_code == 201
    assert str((await SurveyMedia.objects.aget()).response_id) == stored.json()["id"]

    detail = survey_url(charity, survey, f"/responses/{stored.json()['id']}")
    link = (await client.get(detail, headers=auth_headers(owner_user))).json()["answers"]["q_photo"]["url"]
    opened = await client.get("/api/v1" + link.split("/api/v1", 1)[1])
    assert opened.status_code == 200 and opened.headers["content-type"].startswith("image/")
    # A sensitive photo: no link without the permission, and a link of one's own does not open.
    shown = (await client.get(detail, headers=auth_headers(manager))).json()["answers"]["q_photo"]
    assert shown == {"hidden": True}
    from apps.uploads import links

    own = await sync_to_async(links.mint)("survey_media", media["media_id"], viewer=manager.pk)
    assert (await client.get("/api/v1" + own.split("/api/v1", 1)[1])).status_code in (403, 404)


async def test_a_photo_no_answer_used_is_cleaned_up(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, question("q_photo", "photo"))
    for _ in range(2):
        await client.post(
            survey_url(charity, survey, "/media"),
            data={"client_media_id": str(uuid.uuid4()), "question_key": "q_photo"},
            files={"file": ("home.png", PNG, "image/png")}, headers=auth_headers(owner_user),
        )  # fmt: skip
    old = await SurveyMedia.objects.afirst()
    await SurveyMedia.objects.filter(id=old.id).aupdate(created_at=timezone.now() - timedelta(days=36))
    await sync_to_async(call_command)("surveys_tick", verbosity=0)
    assert await SurveyMedia.objects.acount() == 1 and not await SurveyMedia.objects.filter(id=old.id).aexists()


# ── the public link ──


def public_url(survey, suffix: str = "") -> str:
    return f"/api/v1/public/surveys/{survey.public_token}{suffix}"


async def shown_form(client, survey) -> dict:
    answer = await client.get(public_url(survey))
    assert answer.status_code == 200, answer.text
    return answer.json()


async def answer_publicly(client, survey, shown: dict | None = None, **extra):
    shown = shown or await shown_form(client, survey)
    body = {"version_id": shown["version"]["id"], "language": "en", "answers": dict(ANSWERS), "consent": True,
            "ticket": shown["ticket"], **extra}  # fmt: skip
    return await client.post(public_url(survey, "/responses"), json=body)


async def test_the_public_link_takes_an_answer_with_consent_and_names_nobody(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, public_enabled=True)
    shown = await shown_form(client, survey)
    assert shown["charity_name"] == charity.name and "id" not in shown and "public_token" not in shown
    assert said(await answer_publicly(client, survey, shown, consent=False)) == (400, "consent_required")
    assert (await answer_publicly(client, survey, shown)).status_code == 201
    response = await SurveyResponse.objects.aget()
    assert response.channel == "public" and response.consent_at and response.consent_text
    assert response.respondent_id is None and len(response.ip_hash) == 64  # a keyed hash, not the address
    assert response.sensitive_answers["q_name"] == "Mary" and "q_name" not in response.answers


async def test_bots_forged_tickets_and_second_answers_are_stopped(client, charity, owner_user, monkeypatch):
    survey = await sync_to_async(new_survey)(charity, owner_user, public_enabled=True, one_response_per_person=True)
    other = await sync_to_async(new_survey)(charity, owner_user, public_enabled=True)
    shown, device = await shown_form(client, survey), {"respondent_key": "k" * 20}
    # The honeypot answers like a success and stores nothing.
    assert (await answer_publicly(client, survey, shown, website="spam", **device)).status_code == 201
    assert not await SurveyResponse.objects.aexists()
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 60)
    assert said(await answer_publicly(client, survey, shown, **device)) == (400, "too_fast")
    monkeypatch.setattr(security, "MIN_FILL_SECONDS", 0)
    for ticket in ("forged", (await shown_form(client, other))["ticket"]):
        refused = await answer_publicly(client, survey, shown, ticket=ticket, **device)
        assert said(refused) == (400, "invalid_ticket")
    assert (await answer_publicly(client, survey, shown, **device)).status_code == 201
    reused = await answer_publicly(client, survey, shown, respondent_key="j" * 20)
    assert said(reused) == (400, "invalid_ticket")
    assert said(await answer_publicly(client, survey, **device)) == (409, "already_answered")
    assert await SurveyResponse.objects.acount() == 1


async def test_the_public_link_counts_answers_per_address(client, charity, owner_user, monkeypatch):
    monkeypatch.setattr("api.ratelimit.time.time", lambda: 1_800_000_001.0)
    survey = await sync_to_async(new_survey)(charity, owner_user, public_enabled=True)
    shown = await shown_form(client, survey)
    statuses = [(await answer_publicly(client, survey, shown, website="spam")).status_code for _ in range(11)]
    assert statuses == [201] * 10 + [429]


async def test_a_closed_public_link_is_not_found(client, charity, owner_user):
    survey = await sync_to_async(new_survey)(charity, owner_user, public_enabled=True)
    shown = await shown_form(client, survey)

    async def is_gone() -> bool:
        read, sent = await client.get(public_url(survey)), await answer_publicly(client, survey, shown)
        return said(read) == said(sent) == (404, "not_found")

    rows = Survey.objects.filter(id=survey.id)
    for change in (
        {"status": "closed"}, {"public_enabled": False}, {"closes_at": timezone.now() - timedelta(hours=1)},
        {"opens_at": timezone.now() + timedelta(hours=1)},
    ):  # fmt: skip
        await rows.aupdate(**change)
        assert await is_gone(), change
        await rows.aupdate(status="open", public_enabled=True, closes_at=None, opens_at=None)
    assert (await client.get(public_url(survey))).status_code == 200
    renewed = await client.post(survey_url(charity, survey, "/regenerate-token"), headers=auth_headers(owner_user))
    assert renewed.json()["public_token"] != survey.public_token and await is_gone()
    await survey.arefresh_from_db()
    await sync_to_async(switch_modules)(charity, surveys=False)
    assert await is_gone()
    assert not await SurveyResponse.objects.aexists()
