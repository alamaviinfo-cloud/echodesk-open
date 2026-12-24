"""The section lock: child files open only on a sign-in whose person typed their password again a short while ago.
Every unlock, failed try, lock and look at a file is a row of the access log."""

import uuid
from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from api.auth.services import create_access_token
from apps.accounts.models import RefreshTokenFamily
from apps.beneficiaries.models import Beneficiary
from apps.orphans import stepup
from apps.orphans.models import OrphanAccessLog, OrphanStepUp
from tests.child_files import PROGRAM, TEAM, astaff, make_file, modules_on, new_household, send, staff_with, url
from tests.conftest import auth_headers, sign_in_id
from tests.people import member_with, sign_in, unlock_orphans

pytestmark = pytest.mark.django_db(transaction=True)

PASSWORD = "testpass123"
REQUIRED = "error.orphans.step_up_required"


@pytest.fixture
def staff(charity, make_user):
    """Signed in, with every programme permission, and the section still locked."""
    modules_on(charity)
    user = staff_with(charity, make_user, "staff@example.org", *TEAM, unlocked=False)
    sign_in(user)
    return user


@pytest.fixture
def household(charity):
    return new_household(charity)


async def _unlock(client, charity, user, password: str = PASSWORD):
    return await send(client, "POST", charity, user, "/step-up", {"password": password})


async def _unlocked(client, charity, user) -> OrphanStepUp:
    response = await _unlock(client, charity, user)
    assert response.status_code == 200, response.text
    return await OrphanStepUp.objects.aget(user=user, charity=charity)


async def _is_locked(client, charity, user, path: str = "") -> bool:
    response = await send(client, "GET", charity, user, path)
    if response.status_code == 200:
        return False
    assert (response.status_code, response.json()["detail"]) == (403, REQUIRED)
    return True


async def _actions(charity) -> list[str]:
    return [row.action async for row in OrphanAccessLog.objects.filter(charity=charity).order_by("id")]


async def test_every_route_is_locked_until_the_password_is_typed_again(client, charity, staff, household, make_user):
    colleague = await astaff(charity, make_user, "colleague@example.org", *TEAM)
    made = await make_file(client, charity, colleague, household)
    for path in ("", f"/{made['id']}", f"/{made['id']}/documents", "/access-log", "/settings", "/tasks", "/export.xlsx",
                 "/imports", "/open-items"):  # fmt: skip
        assert await _is_locked(client, charity, staff, path), path
    status = (await send(client, "GET", charity, staff, "/step-up")).json()
    assert (status["method"], status["unlocked_until"]) == ("password", None)
    wrong = await _unlock(client, charity, staff, "not-the-password")
    assert (wrong.status_code, wrong.json()["detail"]) == (400, "error.orphans.step_up_failed")
    assert await _is_locked(client, charity, staff)
    await _unlocked(client, charity, staff)
    assert not await _is_locked(client, charity, staff, f"/{made['id']}")
    # Identity needs nothing more than the open section and its permission.
    assert (await send(client, "POST", charity, staff, f"/{made['id']}/identity")).status_code == 200

    own = [row async for row in OrphanAccessLog.objects.filter(charity=charity, user_ref=staff.id).order_by("id")]
    assert [row.action for row in own] == ["step_up_failed", "step_up", "view", "identity"]
    assert own[2].file_number == made["file_number"]
    assert "not-the-password" not in str([row.detail for row in own])


async def test_locking_closes_every_sign_in_and_every_file_link_at_once(client, charity, staff):
    await _unlocked(client, charity, staff)
    assert await sync_to_async(stepup.links_open)(staff.id, charity.id)
    assert (await send(client, "DELETE", charity, staff, "/step-up")).status_code == 204
    assert await _is_locked(client, charity, staff)
    assert not await sync_to_async(stepup.links_open)(staff.id, charity.id)
    assert (await _actions(charity))[-1] == "lock"


async def test_an_unlock_runs_out_and_moves_on_with_use(client, charity, staff):
    row = await _unlocked(client, charity, staff)
    row.expires_at = timezone.now() + timedelta(minutes=2)
    await row.asave(update_fields=["expires_at"])
    assert not await _is_locked(client, charity, staff)
    await row.arefresh_from_db()
    assert row.expires_at > timezone.now() + timedelta(minutes=stepup.MINUTES - 1)
    row.expires_at = timezone.now() - timedelta(seconds=1)
    await row.asave(update_fields=["expires_at"])
    assert await _is_locked(client, charity, staff)


async def test_an_unlock_ends_after_twelve_hours_however_busy(client, charity, staff):
    row = await _unlocked(client, charity, staff)
    row.verified_at = timezone.now() - timedelta(hours=stepup.MAX_HOURS, minutes=1)
    row.expires_at = timezone.now() + timedelta(minutes=10)
    await row.asave(update_fields=["verified_at", "expires_at"])
    assert await _is_locked(client, charity, staff)


async def test_an_unlock_is_for_one_sign_in_and_one_organization(client, charity, other_charity, staff, make_user):
    def seat_elsewhere():
        from apps.rbac.models import Role, RoleAssignment
        from apps.tenants.models import Membership
        from tests.people import set_permissions

        modules_on(other_charity)
        membership = Membership.objects.create(user=staff, charity=other_charity, status=Membership.Status.ACTIVE)
        role = Role.objects.create(charity=other_charity, name="Programme", hierarchy_level=20)
        set_permissions(role, *TEAM)
        RoleAssignment.objects.create(membership=membership, role=role)

    await sync_to_async(seat_elsewhere)()
    await _unlocked(client, charity, staff)
    assert await _is_locked(client, other_charity, staff)
    # The same person signed in on another device.
    family = await RefreshTokenFamily.objects.acreate(
        id=uuid.uuid4(), user=staff, expires_at=timezone.now() + timedelta(days=1)
    )
    token, _ = create_access_token(staff, str(family.id))
    answer = await client.get(url(charity), headers={"Authorization": f"Bearer {token}"})
    assert (answer.status_code, answer.json()["detail"]) == (403, REQUIRED)


async def test_the_unlock_ends_with_its_sign_in(client, charity, staff):
    """Signing out closes the section at once, though the access token still lives for some minutes."""
    await _unlocked(client, charity, staff)
    await RefreshTokenFamily.objects.filter(id=sign_in_id(staff)).aupdate(revoked_at=timezone.now())
    assert await _is_locked(client, charity, staff)
    again = await _unlock(client, charity, staff)
    assert (again.status_code, again.json()["detail"]) == (400, "error.orphans.sign_in_again")


async def test_five_wrong_tries_and_the_person_waits(client, charity, staff):
    for _ in range(5):
        assert (await _unlock(client, charity, staff, "wrong")).status_code == 400
    assert (await _unlock(client, charity, staff)).status_code == 429
    assert await _is_locked(client, charity, staff)


async def test_an_account_without_a_password_cannot_unlock(client, charity, staff):
    def no_password():
        staff.set_unusable_password()
        staff.save(update_fields=["password"])

    await sync_to_async(no_password)()
    refused = await _unlock(client, charity, staff, "")
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.orphans.step_up_unavailable")


async def test_with_two_factor_on_the_code_is_asked_and_not_the_password(client, charity, staff, monkeypatch):
    from apps.accounts import two_factor

    monkeypatch.setattr(two_factor, "is_enabled", lambda user: True)
    monkeypatch.setattr(two_factor, "verify", lambda user, code: code == "123456")
    assert (await _unlock(client, charity, staff)).status_code == 400
    opened = await send(client, "POST", charity, staff, "/step-up", {"code": "123456"})
    assert (opened.status_code, opened.json()["method"]) == (200, "two_factor")


async def test_without_a_child_file_permission_the_lock_is_never_mentioned(
    client, charity, staff, member_user, outsider_user
):
    for user in (member_user, outsider_user):
        await sync_to_async(sign_in)(user)
        for method, path in (("GET", ""), ("GET", "/step-up"), ("POST", "/step-up")):
            refused = await send(client, method, charity, user, path, {} if method == "POST" else None)
            assert refused.status_code == 403 and refused.json()["detail"] != REQUIRED, (method, path)


async def test_the_children_stay_hidden_in_the_register_while_the_section_is_locked(
    client, charity, household, make_user, staff
):
    def reader():
        user = member_with(charity, make_user, "register@example.org", PROGRAM, "beneficiaries.view")
        sign_in(user)
        return user

    user = await sync_to_async(reader)()
    colleague = await astaff(charity, make_user, "colleague@example.org", *TEAM)
    made = await make_file(client, charity, colleague, household)
    person = f"/api/v1/charities/{charity.id}/beneficiaries/{made['child_id']}"
    assert await Beneficiary.objects.filter(id=made["child_id"]).aexists()
    assert (await client.get(person, headers=auth_headers(user))).status_code == 404
    await sync_to_async(unlock_orphans)(user, charity)
    assert (await client.get(person, headers=auth_headers(user))).status_code == 200


async def test_the_access_log_shows_ones_own_rows_unless_one_keeps_the_settings(client, charity, staff, make_user):
    reader = await astaff(charity, make_user, "reader@example.org", PROGRAM, unlocked=False)
    await sync_to_async(sign_in)(reader)
    for user in (staff, reader):
        await _unlocked(client, charity, user)
    own = (await send(client, "GET", charity, reader, "/access-log")).json()
    assert own and {row["user"]["id"] for row in own} == {str(reader.id)}
    every = (await send(client, "GET", charity, staff, "/access-log")).json()
    assert {row["user"]["id"] for row in every} == {str(staff.id), str(reader.id)}
