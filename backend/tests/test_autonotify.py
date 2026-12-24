"""Automatic notifications: a rule reaches a person once, at a decent hour, unless they opted out or the module is off."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone

from apps.autonotify import engine, optouts
from apps.autonotify.contracts import (
    EMAIL,
    IMMEDIATE,
    REMINDER,
    TRANSACTIONAL,
    Anchor,
    Audience,
    Deadline,
    Recipient,
    RecordKind,
    RuleSpec,
    Template,
)
from apps.autonotify.models import AutoNotifyOptOut, AutoNotifyRule, AutoNotifySend, AutoNotifySettings
from apps.autonotify.registry import installed
from apps.tenants.models import Charity
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules

pytestmark = pytest.mark.django_db(transaction=True)

NOON = datetime(2030, 1, 10, 12, 0, tzinfo=timezone.get_fixed_timezone(0))
PERSON = "person@example.org"
API = "/api/v1/charities/{}/auto-notifications"
OPT_OUT = "/api/v1/public/auto-notifications/unsubscribe"


@dataclass
class Visit:
    """A made-up record of the volunteers module: a visit on a date, with the people to remind."""

    charity_id: object
    at: datetime
    people: list = field(default_factory=lambda: [Recipient(ref="tests.person:1", name="Deniz", email=PERSON)])
    pk: str = field(default_factory=lambda: str(uuid4()))


def _templates(subject):
    return {locale: Template(subject=subject, body="Hello {first_name}") for locale in ("en", "tr", "ar")}


@pytest.fixture
def visits(charity):
    """The records of the made-up module, with its two rules installed: a reminder a day before, and a receipt."""
    records = []
    kind = RecordKind(
        key="tests.visit",
        label_key="visit",
        module="volunteers",
        load=lambda charity, ids: {v.pk: v for v in records if v.pk in ids},
        anchors=(Anchor("at", "at", lambda visit: visit.at),),
        audiences=(Audience("people", "people", lambda visit: visit.people),),
        candidates=lambda charity, anchor, start, end: list(records),
        view_permission="volunteers.view",
        labels=lambda charity, ids: {v.pk: "A visit" for v in records if v.pk in ids},
    )
    common = {"record_kind": kind.key, "audience": "people"}
    reminder = RuleSpec(
        key="tests.reminder",
        label_key="reminder",
        category=REMINDER,
        templates=_templates("A visit tomorrow"),
        anchor="at",
        offset_minutes=-24 * 60,
        min_offset_minutes=-7 * 24 * 60,
        latest=Deadline("at"),
        **common,
    )
    receipt = RuleSpec(
        key="tests.receipt",
        label_key="receipt",
        category=TRANSACTIONAL,
        templates=_templates("We got it"),
        trigger=IMMEDIATE,
        **common,
    )
    switch_modules(charity, volunteers=True)
    Charity.objects.filter(pk=charity.pk).update(timezone="UTC")
    with installed([kind], [reminder, receipt]):
        yield records


@pytest.fixture
def due(charity, visits):
    """A visit whose reminder is due at NOON."""
    visits.append(Visit(charity.pk, NOON + timedelta(days=1)))
    return visits[0]


def _subjects(mailoutbox):
    return [mail.subject for mail in mailoutbox]


def _row(**filters):
    return AutoNotifySend.objects.get(**filters)


# ── Once ─────────────────────────────────────────────────────────────────────


def test_a_reminder_goes_once(due, mailoutbox):
    engine.tick(NOON - timedelta(minutes=5))
    assert mailoutbox == []
    for minutes in (0, 0, 5):
        engine.tick(NOON + timedelta(minutes=minutes))
    assert _subjects(mailoutbox) == ["A visit tomorrow"]
    assert "Hello Deniz" in mailoutbox[0].body
    # The visit moved: a reminder for the new date.
    due.at += timedelta(days=3)
    engine.tick(NOON + timedelta(days=3))
    assert len(mailoutbox) == 2


def test_a_reminder_missed_for_long_is_not_sent_late(due, mailoutbox):
    engine.tick(NOON + timedelta(hours=7))
    assert mailoutbox == []


def test_firing_a_rule_never_breaks_the_caller(charity, due, mailoutbox):
    with transaction.atomic():
        assert engine.fire("tests.receipt", due).rows[0].status == "queued"
        assert mailoutbox == []
    assert _subjects(mailoutbox) == ["We got it"]

    class Broken(list):
        def __iter__(self):
            raise RuntimeError

    due.people = Broken()
    with transaction.atomic():
        Charity.objects.filter(pk=charity.pk).update(name="Renamed")
        assert engine.fire("tests.receipt", due).reason == "error"
    assert Charity.objects.get(pk=charity.pk).name == "Renamed"


# ── When and whether ─────────────────────────────────────────────────────────


def test_quiet_hours_hold_reminders_back_but_not_receipts(charity, due, mailoutbox):
    night = NOON.replace(hour=23)
    due.at = night + timedelta(days=1)
    engine.tick(night)
    engine.fire("tests.receipt", due, now=night)
    assert _subjects(mailoutbox) == ["We got it"]
    assert _row(rule_key="tests.reminder").status == "deferred"
    engine.tick(night + timedelta(hours=10))
    assert _subjects(mailoutbox) == ["We got it", "A visit tomorrow"]


def test_a_reminder_held_back_past_the_visit_is_dropped(charity, due, mailoutbox):
    AutoNotifyRule.objects.create(charity=charity, rule_key="tests.reminder", offset_minutes=-60)
    due.at = NOON.replace(hour=23)
    engine.tick(NOON.replace(hour=22))
    assert mailoutbox == []
    assert (_row().status, _row().reason) == ("skipped", "too_late")


def test_the_daily_cap(charity, due, mailoutbox):
    AutoNotifySettings.objects.create(charity=charity, daily_cap=1)
    due.people.append(Recipient(ref="tests.person:2", name="Robin", email="robin@example.org"))
    engine.tick(NOON)
    assert len(mailoutbox) == 1
    assert _row(status="deferred").reason == "daily_cap"


@pytest.mark.parametrize("state", ["module off", "blocked", "rule off"])
def test_nothing_is_sent_while_switched_off(charity, due, mailoutbox, state):
    if state == "module off":
        switch_modules(charity, volunteers=False)
    elif state == "blocked":
        Charity.objects.filter(pk=charity.pk).update(is_active=False)
    else:
        for rule in ("tests.reminder", "tests.receipt"):
            AutoNotifyRule.objects.create(charity=charity, rule_key=rule, enabled=False)
    engine.tick(NOON)
    assert engine.fire("tests.receipt", due).rows == []
    assert mailoutbox == []


def test_a_held_reminder_asks_again_before_it_goes(charity, due, mailoutbox):
    night = NOON.replace(hour=23)
    due.at = night + timedelta(days=1)
    engine.tick(night)
    switch_modules(charity, volunteers=False)
    engine.tick(night + timedelta(hours=10))
    assert (_row().status, _row().reason) == ("skipped", "module_off")
    assert mailoutbox == []


def test_a_record_of_another_organization_is_dropped(charity, other_charity, visits, mailoutbox):
    """Even when the module hands it over by mistake."""
    visits.append(Visit(other_charity.pk, NOON + timedelta(days=1)))
    engine.run_charity(charity, [engine.current().rule("tests.reminder")], NOON, engine.Counter())
    assert mailoutbox == []


# ── Opting out ───────────────────────────────────────────────────────────────


def _opt_out_token(mail) -> str:
    return re.search(r"/unsubscribe/([^\s\"]+)", mail.body).group(1)


async def test_the_link_in_a_reminder_stops_reminders_but_not_receipts(client, charity, due, mailoutbox):
    await sync_to_async(engine.tick)(NOON)
    token = _opt_out_token(mailoutbox[0])
    # Opening the link changes nothing (mail scanners open links).
    looked = await client.get(f"{OPT_OUT}/{token}")
    assert looked.json() == {"charity_name": charity.name, "unsubscribed": False}
    assert await AutoNotifyOptOut.objects.acount() == 0

    assert (await client.post(f"{OPT_OUT}/{token}")).json()["unsubscribed"] is True
    assert (await client.post(f"{OPT_OUT}/{token}")).status_code == 200
    assert await AutoNotifyOptOut.objects.acount() == 1

    due.at += timedelta(days=5)
    await sync_to_async(engine.tick)(NOON + timedelta(days=5))
    assert (await AutoNotifySend.objects.aget(status="skipped")).reason == "opted_out"
    await sync_to_async(engine.fire)("tests.receipt", due)
    assert _subjects(mailoutbox) == ["A visit tomorrow", "We got it"]


async def test_a_mail_program_can_opt_out_with_one_click(client, due, mailoutbox):
    await sync_to_async(engine.tick)(NOON)
    headers = mailoutbox[0].message()
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    path = "/api/v1" + headers["List-Unsubscribe"].strip("<>").split("/api/v1", 1)[1]
    answer = await client.post(path, data={"List-Unsubscribe": "One-Click"})
    assert answer.status_code == 200
    assert await AutoNotifyOptOut.objects.acount() == 1


async def test_an_opt_out_link_cannot_be_made_up_and_names_nobody(client, charity, other_charity):
    token = optouts.make_token(charity, PERSON)
    assert PERSON not in token and PERSON.split("@")[0] not in token
    for forged in (token[:-1] + ("A" if token[-1] != "A" else "B"), "x"):
        for call in (client.get, client.post):
            refused = await call(f"{OPT_OUT}/{forged}")
            assert (refused.status_code, refused.json()["detail"]) == (404, "error.autonotify.invalid_link")
    assert (await client.post(f"{OPT_OUT}/{token}")).status_code == 200
    # Another organization's list is its own; the address counts in any case.
    assert await sync_to_async(optouts.opted_out)(charity, PERSON.upper())
    assert not await sync_to_async(optouts.opted_out)(other_charity, PERSON)


async def test_opting_out_works_while_the_organization_is_blocked(client, charity):
    token = optouts.make_token(charity, PERSON)
    await Charity.objects.filter(pk=charity.pk).aupdate(is_active=False)
    assert (await client.post(f"{OPT_OUT}/{token}")).status_code == 200


async def test_opt_out_writes_are_limited(client, charity):
    token = optouts.make_token(charity, PERSON)
    answers = [(await client.post(f"{OPT_OUT}/{token}")).status_code for _ in range(21)]
    assert answers == [200] * 20 + [429]


def test_a_person_without_consent_or_address_gets_no_reminder(due, mailoutbox):
    due.people = [
        Recipient(ref="tests.person:1", email=PERSON, consent_email=False),
        Recipient(ref="tests.person:2"),
    ]
    engine.tick(NOON)
    assert mailoutbox == []
    assert set(AutoNotifySend.objects.values_list("reason", flat=True)) == {"no_consent", "no_address"}


# ── The settings screen ──────────────────────────────────────────────────────


async def test_reading_and_changing_need_their_permissions(client, charity, visits, make_user):
    base = API.format(charity.id)
    viewer = auth_headers(await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "autonotify.view"))
    nobody = auth_headers(await sync_to_async(member_with)(charity, make_user, "nobody@example.org"))
    for path in ("rules", "settings", "log"):
        assert (await client.get(f"{base}/{path}", headers=viewer)).status_code == 200
        assert (await client.get(f"{base}/{path}", headers=nobody)).status_code == 403
    changes = [
        await client.patch(f"{base}/rules/tests.reminder", json={"enabled": False}, headers=viewer),
        await client.delete(f"{base}/rules/tests.reminder", headers=viewer),
        await client.post(f"{base}/rules/tests.reminder/send-test", json={}, headers=viewer),
    ]
    assert [answer.status_code for answer in changes] == [403] * 3


async def test_a_changed_rule_applies_and_can_be_put_back(client, charity, owner_user, due, mailoutbox):
    url, headers = f"{API.format(charity.id)}/rules/tests.reminder", auth_headers(owner_user)
    body = {"templates": {"en": {"subject": "See you soon"}}}
    changed = await client.patch(url, json=body, headers=headers)
    assert changed.json()["templates"]["en"]["subject"] == "See you soon"
    unknown = {"templates": {"en": {"body": "Hello {password}"}}}
    assert (await client.patch(url, json=unknown, headers=headers)).status_code == 422
    await sync_to_async(engine.tick)(NOON)
    assert _subjects(mailoutbox) == ["See you soon"]
    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.get(url, headers=headers)).json()["templates"]["en"]["subject"] == "A visit tomorrow"


async def test_rules_of_a_module_that_is_off_are_hidden(client, charity, owner_user, visits):
    base, headers = API.format(charity.id), auth_headers(owner_user)
    assert len((await client.get(f"{base}/rules", headers=headers)).json()) == 2
    await sync_to_async(switch_modules)(charity, volunteers=False)
    assert (await client.get(f"{base}/rules", headers=headers)).json() == []
    assert (await client.get(f"{base}/rules/tests.reminder", headers=headers)).status_code == 404


async def test_the_send_log_shows_only_what_the_reader_may_see(client, charity, owner_user, due, make_user):
    await sync_to_async(engine.tick)(NOON)
    url = f"{API.format(charity.id)}/log"
    listed = await client.get(url, headers=auth_headers(owner_user))
    assert [row["record_label"] for row in listed.json()["items"]] == ["A visit"]
    assert PERSON not in listed.text
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "autonotify.view")
    assert (await client.get(url, headers=auth_headers(viewer))).json()["items"] == []


async def test_a_test_mail_goes_only_to_ones_own_verified_address(client, charity, owner_user, visits, mailoutbox):
    url, headers = f"{API.format(charity.id)}/rules/tests.reminder/send-test", auth_headers(owner_user)
    refused = await client.post(url, json={}, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.autonotify.email_unverified")
    owner_user.email_verified_at = timezone.now()
    await owner_user.asave()
    answers = [(await client.post(url, json={}, headers=headers)).status_code for _ in range(5)]
    assert answers == [202] * 4 + [429]  # the refused try counted as well
    assert {address for mail in mailoutbox for address in mail.to} == {owner_user.email}


async def test_a_sender_name_cannot_carry_an_address(client, charity, owner_user, visits):
    url, headers = f"{API.format(charity.id)}/settings", auth_headers(owner_user)
    body = (await client.get(url, headers=headers)).json()
    refused = await client.put(url, json={**body, "sender_name": "Aid <x@example.org>"}, headers=headers)
    assert refused.status_code == 422


def test_the_rules_of_the_product_are_sound():
    """The registry checks every declaration: texts in three languages, known placeholders, dates and audiences."""
    from apps.autonotify import registry

    registry.reset_discovery()
    rules = registry.current().rules
    assert len(rules) >= 6
    assert all(EMAIL in rule.channels for rule in rules.values())
