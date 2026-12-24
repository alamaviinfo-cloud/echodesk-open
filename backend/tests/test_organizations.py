"""Opening an organization: by the platform admin, or on the server with `create_organization`."""

import re
from io import StringIO
from pathlib import Path

import pytest
from asgiref.sync import sync_to_async
from django.core.management import CommandError, call_command

from apps.accounts.models import User
from apps.tenants import invitation_tokens
from apps.tenants.models import Charity, Invitation, Membership
from config import Settings
from config import settings as app_settings
from tests.conftest import auth_headers

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def platform_admin(make_user, seed_permissions):
    return make_user(email="platform@example.org", is_superuser=True, is_staff=True)


# ── Over HTTP ────────────────────────────────────────────────────────────────


async def test_the_platform_admin_opens_an_organization_without_joining_it(client, platform_admin, outsider_user):
    body = {"name": "River Aid", "owner_email": outsider_user.email}
    made = await client.post("/api/v1/charities", json=body, headers=auth_headers(platform_admin))
    assert made.status_code == 201, made.text
    assert (made.json()["owner_added"], made.json()["invite_url"]) == (True, None)
    url = f"/api/v1/charities/{made.json()['charity']['id']}"
    assert (await client.get(url, headers=auth_headers(platform_admin))).status_code == 403
    assert (await client.get(f"{url}/members", headers=auth_headers(outsider_user))).status_code == 200


async def test_nobody_else_opens_an_organization_or_names_an_owner(client, charity, owner_user, outsider_user):
    body = {"name": "River Aid", "owner_email": "someone@example.org"}
    for user in (owner_user, outsider_user):
        assert (await client.post("/api/v1/charities", json=body, headers=auth_headers(user))).status_code == 403
        url = f"/api/v1/charities/{charity.id}/owner-invitation"
        refused = await client.post(url, json={"email": outsider_user.email}, headers=auth_headers(user))
        assert refused.status_code == 403
    assert await Charity.objects.acount() == 1


async def test_the_platform_admin_cannot_take_an_organization_from_its_owner(client, charity, platform_admin):
    url = f"/api/v1/charities/{charity.id}/owner-invitation"
    refused = await client.post(url, json={"email": platform_admin.email}, headers=auth_headers(platform_admin))
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.tenants.has_owner")
    assert not await Membership.objects.filter(user=platform_admin).aexists()


async def test_an_owner_without_an_account_is_invited_and_becomes_the_owner(client, platform_admin):
    body = {"name": "River Aid", "owner_email": "founder@example.org"}
    made = await client.post("/api/v1/charities", json=body, headers=auth_headers(platform_admin))
    assert made.json()["owner_added"] is False
    token = made.json()["invite_url"].rsplit("/", 1)[1]
    account = {"first_name": "Deniz", "password": "a-much-better-one"}
    joined = await client.post(f"/api/v1/charities/invitations/{token}/register", json=account)
    assert joined.status_code == 201
    assert (await Membership.objects.aget(charity_id=joined.json()["charity_id"])).is_owner


# ── On the server ────────────────────────────────────────────────────────────


def _create(**options) -> str:
    out = StringIO()
    call_command("create_organization", stdout=out, **options)
    return out.getvalue()


def test_the_command_makes_a_working_organization(outsider_user, seed_permissions):
    _create(name="River Aid", owner_email=outsider_user.email.upper())
    charity = Charity.objects.get(name="River Aid")
    membership = Membership.objects.get(charity=charity)
    assert (membership.user, membership.is_owner, membership.status) == (outsider_user, True, "active")
    assert {"Owner", "Admin", "Manager", "Staff", "Member"} <= set(charity.roles.values_list("name", flat=True))


def test_the_command_prints_the_link_only_while_mail_is_not_delivered(seed_permissions, monkeypatch, mailoutbox):
    printed = _create(name="River Aid", owner_email="founder@example.org").splitlines()
    assert printed[-1].startswith("http") and "/invite/" in printed[-1]  # whole, on a line of its own
    monkeypatch.setattr(invitation_tokens, "email_delivers", lambda: True)
    assert "/invite/" not in _create(slug="river-aid", owner_email="founder@example.org")
    assert len(mailoutbox) == 2
    # Invited again, not a second time.
    assert Invitation.objects.filter(grants_ownership=True).count() == 1


@pytest.mark.parametrize(
    "options",
    [
        {"name": "River Aid", "owner_email": "not an address"},
        {"name": " ", "owner_email": "founder@example.org"},
        {"slug": "unknown", "owner_email": "founder@example.org"},
        {"name": "River Aid", "owner_email": "founder@example.org", "currency": "XXZ"},
    ],
)
def test_the_command_refuses_what_it_cannot_do(seed_permissions, options):
    with pytest.raises(CommandError):
        _create(**options)
    assert Charity.objects.count() == 0


def test_the_command_needs_the_permissions_first(db):
    with pytest.raises(CommandError, match="seed_permissions"):
        _create(name="River Aid", owner_email="founder@example.org")


# ── One organization on a server ─────────────────────────────────────────────


@pytest.fixture
def several(monkeypatch):
    return lambda allowed: monkeypatch.setattr(app_settings, "multiple_organizations", allowed)


def test_a_missing_setting_means_one_organization(monkeypatch):
    monkeypatch.delenv("MULTIPLE_ORGANIZATIONS", raising=False)
    assert Settings(_env_file=None, debug=True).multiple_organizations is False


@pytest.mark.parametrize("still_active", [True, False])
async def test_a_second_organization_is_refused_over_http(client, charity, platform_admin, several, still_active):
    several(False)
    await Charity.objects.filter(id=charity.id).aupdate(is_active=still_active)
    body = {"name": "River Aid", "owner_email": "founder@example.org"}
    refused = await client.post("/api/v1/charities", json=body, headers=auth_headers(platform_admin))
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.tenants.single_organization")
    assert await Charity.objects.acount() == 1 and not await Invitation.objects.aexists()


def test_a_second_organization_is_refused_on_the_server(charity, seed_permissions, several):
    several(False)
    with pytest.raises(CommandError, match="MULTIPLE_ORGANIZATIONS"):
        _create(name="River Aid", owner_email="founder@example.org")
    assert Charity.objects.count() == 1 and not Invitation.objects.exists()
    # Another owner for the one that is here has to be asked for by name.
    with pytest.raises(CommandError, match="--add-owner"):
        _create(slug=charity.slug, owner_email="founder@example.org")
    assert "Invited" in _create(slug=charity.slug, owner_email="founder@example.org", add_owner=True)


async def test_an_umbrella_organization_can_switch_it_on(client, charity, platform_admin, owner_user, several):
    several(True)
    body = {"name": "River Aid", "owner_email": "founder@example.org"}
    made = await client.post("/api/v1/charities", json=body, headers=auth_headers(platform_admin))
    assert made.status_code == 201, made.text
    # The setting lets the platform admin add one; it gives nobody else that right.
    assert (await client.post("/api/v1/charities", json=body, headers=auth_headers(owner_user))).status_code == 403
    assert await Charity.objects.acount() == 2


def test_the_command_adds_one_when_it_is_switched_on(charity, seed_permissions, several):
    several(True)
    assert "Created River Aid" in _create(name="River Aid", owner_email="founder@example.org")


async def test_nobody_signs_up_without_a_living_invitation(client, seed_permissions):
    account = {"first_name": "Deniz", "password": "a-much-better-one"}
    refused = await client.post(f"/api/v1/charities/invitations/{'x' * 43}/register", json=account)
    assert "invitation" in refused.json()["detail"] and not refused.is_success and not await User.objects.aexists()


def test_accounts_are_made_in_one_place_only():
    """A second way to sign up would skip the invitation: whoever adds one has to come by here."""
    code = Path(__file__).parent.parent
    makers = [p for folder in ("api", "apps") for p in (code / folder).rglob("*.py")
              if re.search(r"create_user\(|User\.objects\.create\(", p.read_text())]  # fmt: skip
    names = {p.relative_to(code).as_posix() for p in makers}
    assert names == {"api/tenants/services.py", "apps/accounts/managers.py"}


async def test_an_owner_invitation_sent_to_a_wrong_address_ends_with_the_next_one(client, platform_admin):
    headers = auth_headers(platform_admin)
    body = {"name": "River Aid", "owner_email": "wrong@example.org"}
    made = (await client.post("/api/v1/charities", json=body, headers=headers)).json()
    wrong = made["invite_url"].rsplit("/", 1)[1]
    url = f"/api/v1/charities/{made['charity']['id']}/owner-invitation"
    right = (await client.post(url, json={"email": "right@example.org"}, headers=headers)).json()
    account = {"first_name": "Deniz", "password": "a-much-better-one"}
    for token, joins in ((wrong, False), (right["invite_url"].rsplit("/", 1)[1], True), (wrong, False)):
        answer = await client.post(f"/api/v1/charities/invitations/{token}/register", json=account)
        assert (answer.status_code == 201) is joins, answer.text
    assert [m.user.email async for m in Membership.objects.select_related("user")] == ["right@example.org"]


async def test_no_organization_before_the_permissions_are_there(client, make_user):
    admin = await sync_to_async(make_user)(email="platform@example.org", is_superuser=True, is_staff=True)
    body = {"name": "River Aid", "owner_email": "founder@example.org"}
    refused = await client.post("/api/v1/charities", json=body, headers=auth_headers(admin))
    assert (refused.status_code, refused.json()["detail"]) == (409, "error.tenants.permissions_not_seeded")
    assert not await Charity.objects.aexists()
