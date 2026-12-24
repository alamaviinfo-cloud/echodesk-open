"""Password reset and e-mail verification by a link in an e-mail."""

from datetime import timedelta

import pytest
import time_machine
from django.utils import timezone

from tests.auth_helpers import AUTH, bearer, cookie_of, link_token, refresh, sign_in
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)

NEW_PASSWORD = "a-much-better-one"


async def _ask(client, email):
    return await client.post(f"{AUTH}/password-reset/request", json={"email": email})


async def _confirm(client, token, password=NEW_PASSWORD):
    return await client.post(f"{AUTH}/password-reset/confirm", json={"token": token, "password": password})


async def test_a_reset_link_sets_the_password_once_and_ends_every_session(client, member_user, mailoutbox):
    session = await sign_in(client, member_user)
    assert (await _ask(client, member_user.email)).status_code == 202
    (mail,) = mailoutbox
    assert mail.to == [member_user.email]
    token = link_token(mail, "/auth/reset-password")

    weak = await _confirm(client, token, "short")
    assert (weak.status_code, weak.json()["detail"]) == (400, "error.auth.weak_password")
    assert (await _confirm(client, token)).status_code == 204
    assert (await sign_in(client, member_user)).status_code == 401
    assert (await sign_in(client, member_user, NEW_PASSWORD)).status_code == 200
    assert (await client.get(f"{AUTH}/me", headers=bearer(session))).status_code == 401
    assert (await refresh(client, cookie_of(session))).status_code == 401

    again = await _confirm(client, token, "yet-another-password")
    assert (again.status_code, again.json()["detail"]) == (400, "error.auth.reset_token_invalid")


async def test_the_answer_never_tells_which_addresses_have_an_account(client, member_user, make_user, mailoutbox):
    from asgiref.sync import sync_to_async

    gone = await sync_to_async(make_user)(email="left@example.org", is_active=False)
    answers = [await _ask(client, email) for email in (member_user.email, "nobody@example.org", gone.email, "not one")]
    assert {(answer.status_code, answer.text) for answer in answers} == {(202, answers[0].text)}
    assert [mail.to for mail in mailoutbox] == [[member_user.email]]


async def test_one_mailbox_is_not_flooded(client, member_user, mailoutbox):
    assert [(await _ask(client, member_user.email)).status_code for _ in range(4)] == [202, 202, 202, 429]
    assert len(mailoutbox) == 3


async def test_a_reset_link_lapses_and_cannot_be_altered(client, member_user, mailoutbox):
    await _ask(client, member_user.email)
    token = link_token(mailoutbox[0], "/auth/reset-password")
    for broken in (token[:-1] + ("A" if token[-1] != "A" else "B"), "x", ""):
        assert (await _confirm(client, broken)).status_code == 400
    with time_machine.travel(timezone.now() + timedelta(minutes=61), tick=False):
        assert (await _confirm(client, token)).json()["detail"] == "error.auth.reset_token_invalid"


async def test_verifying_the_address(client, member_user, mailoutbox):
    asked = await client.post(f"{AUTH}/verify-email/request", headers=auth_headers(member_user))
    assert asked.status_code == 202
    token = link_token(mailoutbox[0], "/auth/verify-email")
    # A verification link is no way to set a password, and the other way round.
    assert (await _confirm(client, token)).status_code == 400

    assert (await client.post(f"{AUTH}/verify-email/confirm", json={"token": token})).status_code == 200
    me = await client.get(f"{AUTH}/me", headers=auth_headers(member_user))
    assert me.json()["email_verified"] is True
    again = await client.post(f"{AUTH}/verify-email/request", headers=auth_headers(member_user))
    assert (again.status_code, again.json()["detail"]) == (409, "error.auth.email_already_verified")


async def test_a_verification_link_is_for_the_address_it_was_sent_to(client, member_user, mailoutbox):
    await client.post(f"{AUTH}/verify-email/request", headers=auth_headers(member_user))
    token = link_token(mailoutbox[0], "/auth/verify-email")
    member_user.email = "new-address@example.org"
    await member_user.asave()
    refused = await client.post(f"{AUTH}/verify-email/confirm", json={"token": token})
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.auth.verify_token_invalid")
