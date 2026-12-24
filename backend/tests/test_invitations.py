"""Invitations: the link is the only key, it goes to the invited person, and nobody invites past their own role."""

from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.rbac.models import Role, RoleAssignment
from apps.tenants import invitation_tokens
from apps.tenants.models import Invitation, Membership
from tests.auth_helpers import link_token
from tests.conftest import auth_headers
from tests.people import member_with

pytestmark = pytest.mark.django_db(transaction=True)

ACCEPT = "/api/v1/charities/invitations"
INVITED = "new-colleague@example.org"
ACCOUNT = {"first_name": "Deniz", "last_name": "Example", "password": "a-much-better-one"}
LAPSED = "error.invitation.invalid_or_expired"


@pytest.fixture
def mail_works(monkeypatch):
    """As on a server that delivers e-mail: the link is only in the mail."""
    monkeypatch.setattr(invitation_tokens, "email_delivers", lambda: True)


@pytest.fixture
def invite(client, charity, owner_user, mailoutbox):
    async def _invite(email=INVITED, user=owner_user, **body):
        url = f"/api/v1/charities/{charity.id}/invitations"
        return await client.post(url, json={"email": email, **body}, headers=auth_headers(user))

    return _invite


def _join(charity, user, role_name):
    membership = Membership.objects.create(user=user, charity=charity, status=Membership.Status.ACTIVE)
    RoleAssignment.objects.create(membership=membership, role=Role.objects.get(charity=charity, name=role_name))
    return membership


@pytest.fixture
def admin_user(charity, make_user):
    user = make_user(email="admin@example.org")
    _join(charity, user, "Admin")
    return user


# ── The link ─────────────────────────────────────────────────────────────────


async def test_a_new_person_signs_up_through_the_link(client, charity, invite, mail_works, mailoutbox):
    sent = await invite()
    assert sent.status_code == 201
    assert sent.json()["invite_url"] is None
    token = link_token(mailoutbox[0], "/invite")
    assert mailoutbox[0].to == [INVITED]
    assert token not in (await Invitation.objects.aget()).token_hash

    preview = await client.get(f"{ACCEPT}/{token}")
    assert preview.json()["charity_name"] == charity.name
    assert INVITED not in preview.text

    joined = await client.post(f"{ACCEPT}/{token}/register", json=ACCOUNT)
    assert joined.status_code == 201
    user = await get_user_model().objects.aget(email=INVITED)
    assert user.email_verified_at is not None  # the link came through this mailbox
    membership = await Membership.objects.aget(user=user, charity=charity)
    assert (membership.status, membership.is_owner) == ("active", False)
    names = [
        name async for name in Role.objects.filter(assignments__membership=membership).values_list("name", flat=True)
    ]
    assert names == ["Staff"]  # the default role
    # The link is used up.
    assert (await client.post(f"{ACCEPT}/{token}/register", json=ACCOUNT)).json()["detail"] == LAPSED


async def test_someone_with_an_account_accepts_signed_in(
    client, charity, invite, outsider_user, mail_works, mailoutbox
):
    await invite(outsider_user.email)
    token = link_token(mailoutbox[0], "/invite")
    taken = await client.post(f"{ACCEPT}/{token}/register", json=ACCOUNT)
    assert (taken.status_code, taken.json()["detail"]) == (409, "error.invitation.account_exists")
    assert (await client.post(f"{ACCEPT}/{token}/accept")).status_code == 401
    accepted = await client.post(f"{ACCEPT}/{token}/accept", headers=auth_headers(outsider_user))
    assert accepted.status_code == 200
    assert await Membership.objects.filter(user=outsider_user, charity=charity, status="active").aexists()


async def test_a_link_does_not_work_for_someone_else(client, charity, invite, outsider_user, mail_works, mailoutbox):
    await invite()
    token = link_token(mailoutbox[0], "/invite")
    refused = await client.post(f"{ACCEPT}/{token}/accept", headers=auth_headers(outsider_user))
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.invitation.email_mismatch")
    assert not await Membership.objects.filter(user=outsider_user).aexists()


async def test_the_id_and_the_stored_hash_open_nothing(client, invite):
    sent = await invite()
    invitation = await Invitation.objects.aget()
    for guess in (sent.json()["id"], invitation.token_hash):
        assert (await client.get(f"{ACCEPT}/{guess}")).status_code == 404
        assert (await client.post(f"{ACCEPT}/{guess}/register", json=ACCOUNT)).status_code == 400


async def test_a_lapsed_replaced_or_revoked_link_is_dead(client, charity, owner_user, invite, mail_works, mailoutbox):
    invitation = (await invite()).json()["id"]
    base, headers = f"/api/v1/charities/{charity.id}/invitations/{invitation}", auth_headers(owner_user)

    async def works(mail):
        token = link_token(mail, "/invite")
        answer = await client.post(f"{ACCEPT}/{token}/register", json={**ACCOUNT, "password": "short"})
        assert answer.status_code == 400
        # A live link gets as far as the password.
        return answer.json()["detail"] == "error.auth.weak_password"

    assert await works(mailoutbox[0])
    assert (await client.post(f"{base}/resend", headers=headers)).status_code == 200
    assert not await works(mailoutbox[0])
    assert await works(mailoutbox[1])

    await Invitation.objects.aupdate(expires_at=timezone.now() - timedelta(minutes=1))
    assert not await works(mailoutbox[1])
    await Invitation.objects.aupdate(expires_at=timezone.now() + timedelta(days=1))
    assert (await client.delete(base, headers=headers)).status_code == 204
    assert not await works(mailoutbox[1])


async def test_resending_is_limited(client, charity, owner_user, invite, mailoutbox):
    invitation = (await invite()).json()["id"]
    url = f"/api/v1/charities/{charity.id}/invitations/{invitation}/resend"
    answers = [(await client.post(url, headers=auth_headers(owner_user))).status_code for _ in range(6)]
    assert answers == [200] * 5 + [429]


# ── The link in the inviter's hands ──────────────────────────────────────────


async def test_without_mail_the_link_is_shown_once_and_proves_no_mailbox(client, charity, owner_user, invite):
    link = (await invite()).json()["invite_url"]
    listed = await client.get(f"/api/v1/charities/{charity.id}/invitations", headers=auth_headers(owner_user))
    assert [row["invite_url"] for row in listed.json()] == [None]
    assert (await client.post(f"{ACCEPT}/{link.rsplit('/', 1)[1]}/register", json=ACCOUNT)).status_code == 201
    assert (await get_user_model().objects.aget(email=INVITED)).email_verified_at is None


async def test_only_the_owner_and_admins_copy_a_link(client, charity, admin_user, make_user, invite, mail_works):
    invitation = (await invite()).json()["id"]
    url = f"/api/v1/charities/{charity.id}/invitations/{invitation}/link"
    inviter = await sync_to_async(member_with)(charity, make_user, "inviter@example.org", "members.invite")
    refused = await client.post(url, headers=auth_headers(inviter))
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.invitation.link_admin_only")
    copied = await client.post(url, headers=auth_headers(admin_user))
    assert "/invite/" in copied.json()["invite_url"]


async def test_an_admin_never_gets_the_link_of_an_ownership_invitation(client, charity, admin_user):
    """Whoever takes that link becomes the owner."""
    invitation = await Invitation.objects.acreate(
        charity=charity, email=INVITED, grants_ownership=True, expires_at=timezone.now() + timedelta(days=1)
    )
    base, headers = f"/api/v1/charities/{charity.id}/invitations", auth_headers(admin_user)
    assert (await client.post(f"{base}/{invitation.pk}/link", headers=headers)).status_code == 404
    resent = await client.post(f"{base}/{invitation.pk}/resend", headers=headers)
    assert resent.json().get("invite_url") is None
    # Inviting the same address makes a separate invitation, and its link makes nobody the owner.
    link = (await client.post(base, json={"email": INVITED}, headers=headers)).json()["invite_url"]
    await client.post(f"{ACCEPT}/{link.rsplit('/', 1)[1]}/register", json=ACCOUNT)
    assert not (await Membership.objects.aget(user__email=INVITED)).is_owner


# ── Who may invite with which role ───────────────────────────────────────────


async def test_nobody_invites_past_their_own_role(client, charity, make_user, admin_user, invite):
    roles = {role.name: str(role.pk) async for role in Role.objects.filter(charity=charity)}
    for name in ("Admin", "Owner"):
        refused = await invite(user=admin_user, role_id=roles[name])
        assert (refused.status_code, refused.json()["detail"]) == (403, "error.role.hierarchy_violation")
    # A role below the inviter that holds more than they do.
    inviter = await sync_to_async(member_with)(charity, make_user, "inviter@example.org", "members.invite")
    strong = await Role.objects.acreate(charity=charity, name="Files", hierarchy_level=1)
    await strong.permissions.aset([p async for p in _permission("files.view_sensitive")])
    refused = await invite(user=inviter, role_id=str(strong.pk))
    assert (refused.status_code, refused.json()["detail"]) == (403, "error.rbac.cannot_grant_unheld")
    assert await Invitation.objects.acount() == 0
    # The default role is what everyone on the staff has: any inviter may hand it out.
    assert (await invite(user=inviter)).status_code == 201


def _permission(codename):
    from apps.rbac.models import Permission

    return Permission.objects.filter(codename=codename)


async def test_inviting_needs_the_permission_and_a_new_address(client, invite, member_user, member_membership):
    assert (await invite(user=member_user)).status_code == 403
    again = await invite(member_user.email.upper())
    assert (again.status_code, again.json()["detail"]) == (409, "error.invitation.already_member")


async def test_an_invitation_does_not_lift_a_suspension(client, charity, invite, member_user, member_membership):
    member_membership.status = Membership.Status.SUSPENDED
    await member_membership.asave()
    link = (await invite(member_user.email)).json()["invite_url"]
    await client.post(f"{ACCEPT}/{link.rsplit('/', 1)[1]}/accept", headers=auth_headers(member_user))
    await member_membership.arefresh_from_db()
    assert member_membership.status == Membership.Status.SUSPENDED
    refused = await client.get(f"/api/v1/charities/{charity.id}", headers=auth_headers(member_user))
    assert refused.status_code == 403
