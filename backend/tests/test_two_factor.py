"""Two-factor sign-in: an authenticator app and one-use recovery codes."""

import time

import pytest
import time_machine

from apps.accounts import totp
from apps.accounts.models import UserTwoFactor
from tests.auth_helpers import AUTH, PASSWORD, bearer, cookie_of, refresh, sign_in

pytestmark = pytest.mark.django_db(transaction=True)

TWO_FACTOR = f"{AUTH}/two-factor"


def _code(secret, steps=0) -> str:
    """The app's code now, or some 30-second steps from now (each code works once)."""
    return totp.totp(secret, time.time() + steps * totp.STEP_SECONDS)


async def _turn_on(client, user):
    """(secret, recovery codes, headers of the session that turned it on)"""
    headers = bearer(await sign_in(client, user))
    setup = await client.post(f"{TWO_FACTOR}/setup", json={"password": PASSWORD}, headers=headers)
    secret = setup.json()["secret"]
    confirmed = await client.post(f"{TWO_FACTOR}/confirm", json={"code": _code(secret)}, headers=headers)
    assert confirmed.status_code == 200, confirmed.text
    tokens = confirmed.json()["tokens"]
    return secret, confirmed.json()["recovery_codes"], {"Authorization": f"Bearer {tokens['access_token']}"}


async def _finish(client, ticket, code):
    return await client.post(TWO_FACTOR, json={"ticket": ticket, "code": code})


async def test_sign_in_needs_the_code_as_well(client, member_user):
    secret, _, _ = await _turn_on(client, member_user)
    challenge = await sign_in(client, member_user)
    assert set(challenge.json()) == {"two_factor_required", "ticket"}
    assert "set-cookie" not in challenge.headers
    ticket = challenge.json()["ticket"]
    # The ticket itself opens nothing.
    assert (await client.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {ticket}"})).status_code == 401

    wrong = await _finish(client, ticket, "000000")
    assert (wrong.status_code, wrong.json()["detail"]) == (401, "error.auth.two_factor_invalid_code")
    code = _code(secret, 1)
    done = await _finish(client, ticket, code)
    assert done.status_code == 200
    assert (await client.get(f"{AUTH}/me", headers=bearer(done))).json()["two_factor_enabled"] is True
    # A code seen over the shoulder does not work a second time.
    assert (await _finish(client, ticket, code)).status_code == 401


async def test_a_recovery_code_works_once(client, member_user):
    _, codes, headers = await _turn_on(client, member_user)
    assert len(set(codes)) == 8
    stored = (await UserTwoFactor.objects.aget(user=member_user)).recovery_codes
    assert not set(codes) & set(stored)

    ticket = (await sign_in(client, member_user)).json()["ticket"]
    assert (await _finish(client, ticket, codes[0].upper())).status_code == 200
    assert (await _finish(client, ticket, codes[0])).status_code == 401
    left = await client.get(f"{TWO_FACTOR}/status", headers=headers)
    assert left.json()["recovery_codes_left"] == 7


async def test_a_ticket_ends_after_five_minutes_and_with_the_password(client, member_user):
    _, codes, _ = await _turn_on(client, member_user)
    ticket = (await sign_in(client, member_user)).json()["ticket"]
    with time_machine.travel(time.time() + 301, tick=False):
        late = await _finish(client, ticket, codes[0])
    assert (late.status_code, late.json()["detail"]) == (401, "error.auth.two_factor_ticket_invalid")
    member_user.set_password("a-much-better-one")
    await member_user.asave()
    assert (await _finish(client, ticket, codes[0])).json()["detail"] == "error.auth.two_factor_ticket_invalid"


async def test_guessing_codes_is_slowed_down(client, member_user):
    _, codes, _ = await _turn_on(client, member_user)
    ticket = (await sign_in(client, member_user)).json()["ticket"]
    for _ in range(8):
        assert (await _finish(client, ticket, "000000")).status_code == 401
    assert (await _finish(client, ticket, codes[0])).status_code == 429


async def test_turning_it_on_needs_the_password_and_ends_the_other_sessions(client, member_user):
    elsewhere = await sign_in(client, member_user)
    refused = await client.post(f"{TWO_FACTOR}/setup", json={"password": "wrong"}, headers=bearer(elsewhere))
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.auth.wrong_password")
    # Not on before a code from the app proved that it works.
    await client.post(f"{TWO_FACTOR}/setup", json={"password": PASSWORD}, headers=bearer(elsewhere))
    assert "access_token" in (await sign_in(client, member_user)).json()

    _, _, here = await _turn_on(client, member_user)
    assert (await client.get(f"{AUTH}/me", headers=here)).status_code == 200
    assert (await client.get(f"{AUTH}/me", headers=bearer(elsewhere))).status_code == 401
    assert (await refresh(client, cookie_of(elsewhere))).status_code == 401


async def test_turning_it_off_needs_a_code(client, member_user):
    _, codes, headers = await _turn_on(client, member_user)
    refused = await client.post(f"{TWO_FACTOR}/disable", json={"code": "000000"}, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.auth.two_factor_invalid_code")
    assert (await client.post(f"{TWO_FACTOR}/disable", json={"code": codes[0]}, headers=headers)).status_code == 200
    assert "access_token" in (await sign_in(client, member_user)).json()


async def test_the_secret_is_stored_encrypted(client, member_user):
    secret, _, _ = await _turn_on(client, member_user)
    assert secret not in (await UserTwoFactor.objects.aget(user=member_user)).secret_encrypted


# RFC 6238 appendix B: the SHA-1 test key "12345678901234567890" (the same bytes in base32), last 6 of the 8 digits.
@pytest.mark.parametrize(("moment", "code"), [(59, "287082"), (1111111109, "081804"), (20000000000, "353130")])
def test_codes_are_the_ones_every_authenticator_app_shows(moment, code):
    assert totp.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", moment) == code
