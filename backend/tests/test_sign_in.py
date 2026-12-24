"""Signing in with a password, the refresh cookie and its rotation, sign-out, and which tokens open the API."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from asgiref.sync import sync_to_async

from api.auth.services import JWT_ALGORITHM, JWT_SECRET_KEY, create_access_token, create_refresh_token
from apps.accounts.models import RefreshTokenFamily
from apps.mailer import messages, services
from tests.auth_helpers import AUTH, FROM_THE_APP, PASSWORD, bearer, cookie_of, refresh, sign_in
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)


async def _opens(client, headers) -> bool:
    return (await client.get(f"{AUTH}/me", headers=headers)).status_code == 200


# ── Password ─────────────────────────────────────────────────────────────────


async def test_sign_in_opens_the_api_and_keeps_the_refresh_token_out_of_the_answer(client, member_user):
    answer = await sign_in(client, member_user)
    assert answer.status_code == 200
    assert set(answer.json()) == {"access_token", "access_token_expires", "refresh_token_expires"}
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api/v1/auth" in cookie
    assert "domain=" not in cookie
    assert await _opens(client, bearer(answer))


async def test_a_wrong_password_and_an_unknown_address_answer_the_same(client, member_user):
    wrong = await sign_in(client, member_user, "not-the-password")
    unknown = await client.post(f"{AUTH}/token", data={"username": "nobody@example.org", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "error.auth.invalid_credentials"}
    assert "set-cookie" not in wrong.headers


async def test_a_person_may_choose_arabic_and_reads_english_where_the_server_has_no_arabic(client, member_user):
    chosen = await client.patch(f"{AUTH}/me", json={"locale": "ar"}, headers=auth_headers(member_user))
    assert (chosen.status_code, chosen.json()["locale"]) == (200, "ar")
    refused = await client.patch(f"{AUTH}/me", json={"locale": "xx"}, headers=auth_headers(member_user))
    assert refused.status_code == 422

    def reset_mail():
        member_user.refresh_from_db()
        return messages.queue_password_reset(member_user, "one-time-token", valid_minutes=60)

    mail = await sync_to_async(reset_mail)()
    english = await sync_to_async(services.render_email)("password_reset", {"valid_minutes": 60}, "en")
    assert mail.subject == english.subject


async def test_a_deactivated_account_is_shut_out(client, member_user):
    signed_in = await sign_in(client, member_user)
    member_user.is_active = False
    await member_user.asave()
    # Signing in again still answers tokens; like the earlier ones they open nothing.
    for session in (signed_in, await sign_in(client, member_user)):
        refused = await client.get(f"{AUTH}/me", headers=bearer(session))
        assert (refused.status_code, refused.json()["detail"]) == (403, "error.auth.account_inactive")
        assert (await refresh(client, cookie_of(session))).status_code == 401


async def test_guessing_one_password_is_slowed_down(client, member_user):
    for _ in range(10):
        assert (await sign_in(client, member_user, "guess")).status_code == 401
    # Also the right password waits now, whatever the case of the address.
    refused = await client.post(f"{AUTH}/token", data={"username": member_user.email.upper(), "password": PASSWORD})
    assert (refused.status_code, refused.json()["detail"]) == (429, "error.rate_limited")


async def test_changing_the_password_ends_the_other_sessions(client, member_user):
    here, elsewhere = await sign_in(client, member_user), await sign_in(client, member_user)
    url = f"{AUTH}/change-password"
    body = {"current_password": "wrong", "new_password": "a-much-better-one"}
    refused = await client.post(url, json=body, headers=bearer(here))
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.auth.wrong_password")

    changed = await client.post(url, json={**body, "current_password": PASSWORD}, headers=bearer(here))
    assert changed.status_code == 200
    assert await _opens(client, bearer(changed))
    assert not await _opens(client, bearer(elsewhere))
    assert (await refresh(client, cookie_of(elsewhere))).status_code == 401


# ── Which tokens open the API ────────────────────────────────────────────────


def _token(user, **changes) -> str:
    claims = {
        "sub": str(user.pk),
        "tv": user.token_version,
        "fam": str(uuid.uuid4()),
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        "token_type": "access",
        **changes,
    }
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


@pytest.mark.parametrize(
    "changes",
    [
        {"scope": "read"},
        {"act": "someone-else"},
        {"charity": "00000000-0000-4000-8000-000000000001"},
        {"gen": 0},
        {"token_type": "refresh"},
        {"token_type": None},
        {"tv": None},
        {"fam": None},
        {"tv": 99},
        {"sub": "00000000-0000-4000-8000-000000000002"},
        {"exp": datetime(2020, 1, 1, tzinfo=UTC)},
    ],
    ids=lambda changes: " ".join(f"{name}={value}"[:24] for name, value in changes.items()),
)
async def test_only_exactly_a_persons_own_access_token_is_accepted(client, member_user, changes):
    assert await _opens(client, {"Authorization": f"Bearer {_token(member_user)}"})
    refused = await client.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {_token(member_user, **changes)}"})
    assert (refused.status_code, refused.json()["detail"]) == (401, "error.auth.invalid_credentials")


async def test_a_token_signed_with_another_key_or_none_is_refused(client, member_user):
    claims = jwt.decode(_token(member_user), options={"verify_signature": False})
    for forged in (jwt.encode(claims, "x" * 64, algorithm=JWT_ALGORITHM), jwt.encode(claims, None, algorithm="none")):
        assert not await _opens(client, {"Authorization": f"Bearer {forged}"})


async def test_a_refresh_token_does_not_open_the_api_nor_an_access_token_the_refresh(client, member_user):
    family = uuid.uuid4()
    refresh_token, _ = create_refresh_token(member_user, family, 0)
    access_token, _ = create_access_token(member_user, family)
    assert not await _opens(client, {"Authorization": f"Bearer {refresh_token}"})
    assert (await refresh(client, access_token)).json()["detail"] == "error.auth.invalid_refresh_token"


# ── Refresh ──────────────────────────────────────────────────────────────────


async def test_refresh_hands_out_the_next_token(client, member_user):
    first = await sign_in(client, member_user)
    second = await refresh(client, cookie_of(first))
    assert second.status_code == 200
    assert cookie_of(second) != cookie_of(first)
    assert await _opens(client, bearer(second))
    assert (await refresh(client, cookie_of(second))).status_code == 200


async def test_a_used_refresh_token_ends_every_session(client, member_user):
    """Someone kept a copy: neither the copy nor any session of the account goes on."""
    stolen = await sign_in(client, member_user)
    other_browser = await sign_in(client, member_user)
    current = await refresh(client, cookie_of(stolen))

    reused = await refresh(client, cookie_of(stolen))
    assert (reused.status_code, reused.json()["detail"]) == (401, "error.auth.refresh_token_reused")
    for session in (current, other_browser):
        assert not await _opens(client, bearer(session))
        assert (await refresh(client, cookie_of(session))).status_code == 401
    assert await RefreshTokenFamily.objects.filter(user=member_user, revoked_at__isnull=True).acount() == 0


@pytest.mark.parametrize(
    ("headers", "code"),
    [
        ({**FROM_THE_APP, "Origin": "https://elsewhere.example.org"}, "error.auth.origin_not_allowed"),
        ({"X-Requested-With": "echodesk"}, "error.auth.origin_not_allowed"),
        ({"Origin": FROM_THE_APP["Origin"]}, "error.auth.client_header_missing"),
    ],
)
async def test_the_cookie_works_only_from_the_web_app(client, member_user, headers, code):
    cookie = cookie_of(await sign_in(client, member_user))
    refused = await refresh(client, cookie, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (403, code)
    # Refused before the token was used up.
    assert (await refresh(client, cookie)).status_code == 200


async def test_sign_out_ends_this_browser_only(client, member_user):
    here, elsewhere = await sign_in(client, member_user), await sign_in(client, member_user)
    client.cookies.clear()
    cookie = {"Cookie": f"{next(iter(here.cookies))}={cookie_of(here)}"}
    assert (await client.post(f"{AUTH}/logout", headers={**FROM_THE_APP, **cookie})).status_code == 204
    assert (await refresh(client, cookie_of(here))).status_code == 401
    assert (await refresh(client, cookie_of(elsewhere))).status_code == 200


# ── The caller's address ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("peer", "forwarded", "expected"),
    [
        ("203.0.113.5", "198.51.100.1", "203.0.113.5"),  # not the proxy: its header is ignored
        ("172.18.0.2", "198.51.100.1, 198.51.100.7", "198.51.100.7"),  # only what the proxy itself added
        ("172.18.0.2", "nonsense", "172.18.0.2"),
    ],
)
def test_a_forged_address_does_not_get_around_the_limits(monkeypatch, peer, forwarded, expected):
    from fastapi import Request

    from api.ratelimit import client_ip
    from config import settings

    monkeypatch.setattr(settings.domain, "trusted_proxies", "172.18.0.0/16")
    scope = {"type": "http", "client": (peer, 1), "headers": [(b"x-forwarded-for", forwarded.encode())]}
    assert client_ip(Request(scope)) == expected


async def test_a_platform_admin_sees_no_organization_data(client, charity, make_user):
    """The superuser opens platform routes only. (Every route of an organization: `test_tenant_isolation`.)"""
    admin = await sync_to_async(make_user)(email="platform@example.org", is_superuser=True, is_staff=True)
    listed = await client.get("/api/v1/charities", headers=auth_headers(admin))
    assert (listed.status_code, listed.json()) == (200, [])
    refused = await client.get(f"/api/v1/charities/{charity.id}/beneficiaries", headers=auth_headers(admin))
    assert refused.status_code == 403
