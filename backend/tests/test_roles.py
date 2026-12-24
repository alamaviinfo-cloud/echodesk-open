"""Roles: nobody hands out more than they have, and whoever changes a team stays below their own level."""

import pytest
from asgiref.sync import sync_to_async

from apps.rbac.models import AuditLog, Permission, Role, RoleAssignment
from apps.rbac.services import NOT_FOR_ADMIN, RBACService
from apps.tenants.models import Membership
from tests.conftest import auth_headers
from tests.people import member_with, role_of, switch_modules

pytestmark = pytest.mark.django_db(transaction=True)

UNHELD = "error.rbac.cannot_grant_unheld"
ABOVE = "error.rbac.role_above_actor"
HIERARCHY = "error.role.hierarchy_violation"
MANAGES_ROLES = ("roles.create", "roles.edit", "roles.delete", "roles.assign", "roles.view")


@pytest.fixture
def base(charity):
    return f"/api/v1/rbac/charities/{charity.id}"


@pytest.fixture
def admin_user(charity, make_user):
    user = make_user(email="admin@example.org")
    membership = Membership.objects.create(user=user, charity=charity, status=Membership.Status.ACTIVE)
    RoleAssignment.objects.create(membership=membership, role=Role.objects.get(charity=charity, name="Admin"))
    return user


@pytest.fixture
def role_manager(charity, make_user):
    """Manages roles from level 20 and holds nothing else."""
    return member_with(charity, make_user, "roles@example.org", *MANAGES_ROLES)


async def _role(charity, name, level, *codenames):
    role = await Role.objects.acreate(charity=charity, name=name, hierarchy_level=level)
    await role.permissions.aset([p async for p in Permission.objects.filter(codename__in=codenames)])
    return role


async def _codenames(role) -> set:
    return {codename async for codename in role.permissions.values_list("codename", flat=True)}


def _refusal(answer):
    return answer.status_code, answer.json()["detail"]


# ── What the system roles hold ───────────────────────────────────────────────


def test_admins_do_not_read_the_sealed_parts_of_child_files(charity):
    admin = Role.objects.get(charity=charity, name="Admin")
    held = set(admin.permissions.values_list("codename", flat=True))
    assert not held & set(NOT_FOR_ADMIN)
    assert held == set(Permission.objects.exclude(codename__in=NOT_FOR_ADMIN).values_list("codename", flat=True))


def test_the_roles_below_admin_read_no_sealed_or_child_records(charity):
    """Managers read the sensitive fields and files of the people they work with; sensitive survey answers and
    assessment fields, child files, and changing members or roles stay above them."""
    reserved = ("orphans.", "roles.create", "roles.edit", "roles.assign", "members.manage", "history.revert")
    held = {
        name: {
            codename
            for codename in Role.objects.get(charity=charity, name=name).permissions.values_list("codename", flat=True)
            if codename.startswith(reserved)
            or any(word in codename for word in ("sensitive", "identity", "health", "protection"))
        }
        for name in ("Manager", "Staff", "Member")
    }
    assert held == {
        "Manager": {"beneficiaries.view_sensitive", "files.view_sensitive", "volunteers.view_sensitive"},
        "Staff": set(),
        "Member": set(),
    }


async def test_permissions_count_only_while_the_member_is_active(client, charity, base, role_manager):
    assert (await client.get(f"{base}/my-permissions", headers=auth_headers(role_manager))).status_code == 200
    await Membership.objects.filter(user=role_manager).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(f"{base}/my-permissions", headers=auth_headers(role_manager))).status_code == 403
    assert await sync_to_async(RBACService.get_user_permissions)(role_manager, charity) == set()


# ── Creating and editing ─────────────────────────────────────────────────────


async def test_a_new_role_stays_below_its_maker_and_holds_nothing_they_lack(client, base, role_manager, owner_user):
    async def create(user, level, *codenames):
        body = {"name": f"New {level}", "hierarchy_level": level, "permission_codenames": list(codenames)}
        return await client.post(f"{base}/roles", json=body, headers=auth_headers(user))

    assert _refusal(await create(role_manager, 20)) == (403, ABOVE)
    assert _refusal(await create(role_manager, 5, "roles.view", "files.view_sensitive")) == (403, UNHELD)
    assert (await create(role_manager, 5, "roles.view")).status_code == 201
    assert (await create(owner_user, 90, "files.view_sensitive")).status_code == 201


async def test_editing_a_role_cannot_add_what_the_editor_lacks(client, charity, base, role_manager):
    role = await _role(charity, "Helpers", 5, "files.view_sensitive")
    url, headers = f"{base}/roles/{role.pk}", auth_headers(role_manager)
    added = await client.patch(
        url, json={"permission_codenames": ["files.view_sensitive", "members.manage"]}, headers=headers
    )
    assert _refusal(added) == (403, UNHELD)
    assert _refusal(await client.patch(url, json={"hierarchy_level": 20}, headers=headers)) == (403, ABOVE)
    # What the role held already may stay, and taking away needs only the right to edit.
    assert (
        await client.patch(url, json={"permission_codenames": ["files.view_sensitive", "roles.view"]}, headers=headers)
    ).status_code == 200
    assert (await client.patch(url, json={"permission_codenames": []}, headers=headers)).status_code == 200
    assert await _codenames(role) == set()


async def test_a_name_that_is_no_permission_is_refused(client, charity, base, owner_user):
    role = await _role(charity, "Helpers", 5, "roles.view")
    headers = auth_headers(owner_user)
    for method, path in (("POST", "/roles"), ("PATCH", f"/roles/{role.pk}")):
        body = {"name": "Readers", "hierarchy_level": 5, "permission_codenames": ["files.view", "files.vew"]}
        refused = await client.request(method, f"{base}{path}", json=body, headers=headers)
        assert _refusal(refused) == (400, "error.role.unknown_permission")
    assert await _codenames(role) == {"roles.view"}
    assert not await Role.objects.filter(charity=charity, name="Readers").aexists()


async def test_an_edited_role_still_says_how_many_hold_it(client, charity, base, owner_user, member_membership):
    role = await _role(charity, "Helpers", 5, "roles.view")
    await RoleAssignment.objects.acreate(membership=member_membership, role=role)
    edited = await client.patch(f"{base}/roles/{role.pk}", json={"name": "Aides"}, headers=auth_headers(owner_user))
    assert (edited.json()["name"], edited.json()["member_count"]) == ("Aides", 1)


async def test_nobody_edits_their_own_role_or_one_above(client, charity, base, role_manager, admin_user):
    own = await sync_to_async(role_of)(role_manager, charity)
    above = await _role(charity, "Above", 30)
    body, headers = {"permission_codenames": []}, auth_headers(role_manager)
    assert _refusal(await client.patch(f"{base}/roles/{own.pk}", json=body, headers=headers)) == (
        403,
        "error.rbac.cannot_edit_own_role",
    )
    assert _refusal(await client.patch(f"{base}/roles/{above.pk}", json=body, headers=headers)) == (403, ABOVE)
    assert _refusal(await client.delete(f"{base}/roles/{above.pk}", headers=headers)) == (403, ABOVE)
    # What administrators may do is the owner's call.
    system_admin = await Role.objects.aget(charity=charity, name="Admin")
    assert _refusal(
        await client.patch(f"{base}/roles/{system_admin.pk}", json=body, headers=auth_headers(admin_user))
    ) == (
        403,
        "error.rbac.owner_only_role",
    )


async def test_system_roles_keep_their_name_and_cannot_be_deleted(client, charity, base, owner_user):
    role = await Role.objects.aget(charity=charity, name="Staff")
    url, headers = f"{base}/roles/{role.pk}", auth_headers(owner_user)
    renamed = await client.patch(url, json={"name": "Crew"}, headers=headers)
    assert _refusal(renamed) == (400, "error.role.system_role_restricted")
    assert _refusal(await client.delete(url, headers=headers)) == (400, "error.role.cannot_delete_system")


# ── Handing out ──────────────────────────────────────────────────────────────


async def test_nobody_hands_out_a_role_past_their_own(client, charity, base, role_manager, member_membership):
    async def assign(role, membership=member_membership):
        body = {"membership_id": str(membership.pk), "role_id": str(role.pk)}
        return await client.post(f"{base}/assign-role", json=body, headers=auth_headers(role_manager))

    admin = await Role.objects.aget(charity=charity, name="Admin")
    assert _refusal(await assign(admin)) == (403, HIERARCHY)
    assert _refusal(await assign(await _role(charity, "Files", 5, "files.view_sensitive"))) == (403, UNHELD)
    # Nor to themselves.
    own_membership = await Membership.objects.aget(user=role_manager)
    assert _refusal(await assign(admin, own_membership)) == (403, HIERARCHY)
    assert (await assign(await _role(charity, "Readers", 5, "roles.view"))).status_code == 201


async def test_taking_a_role_away_needs_a_higher_level(client, charity, base, role_manager, admin_user):
    admin_membership = await Membership.objects.aget(user=admin_user)
    admin = await Role.objects.aget(charity=charity, name="Admin")
    body = {"membership_id": str(admin_membership.pk), "role_id": str(admin.pk)}
    refused = await client.post(f"{base}/unassign-role", json=body, headers=auth_headers(role_manager))
    assert _refusal(refused) == (403, HIERARCHY)


# ── Members ──────────────────────────────────────────────────────────────────


async def test_nobody_suspends_the_owner_themselves_or_someone_above(
    client, charity, owner_user, admin_user, make_user
):
    manager = await sync_to_async(member_with)(
        charity, make_user, "team@example.org", "members.manage", "members.remove", "members.view"
    )

    async def try_on(user, target):
        membership = await Membership.objects.aget(user=target, charity=charity)
        url, headers = f"/api/v1/charities/{charity.id}/members/{membership.pk}", auth_headers(user)
        suspended = await client.patch(url, json={"status": "suspended"}, headers=headers)
        removed = await client.delete(url, headers=headers)
        assert _refusal(suspended) == _refusal(removed)
        return _refusal(suspended)

    assert await try_on(admin_user, owner_user) == (400, "error.membership.cannot_modify_owner")
    assert await try_on(manager, manager) == (400, "error.membership.cannot_modify_self")
    assert await try_on(manager, admin_user) == (403, HIERARCHY)


async def test_a_suspended_member_is_out_at_once_and_comes_back_as_they_were(
    client, charity, owner_user, member_user, member_membership
):
    url = f"/api/v1/charities/{charity.id}"
    member = f"{url}/members/{member_membership.pk}"
    assert (await client.get(url, headers=auth_headers(member_user))).status_code == 200
    await client.patch(member, json={"status": "suspended"}, headers=auth_headers(owner_user))
    assert (await client.get(url, headers=auth_headers(member_user))).status_code == 403
    await client.patch(member, json={"status": "active"}, headers=auth_headers(owner_user))
    assert (await client.get(url, headers=auth_headers(member_user))).status_code == 200
    assert await member_membership.role_assignments.acount() == 1


# ── Suggested roles ──────────────────────────────────────────────────────────


async def test_suggested_roles_follow_the_modules(client, charity, base, owner_user):
    headers = auth_headers(owner_user)

    async def offered():
        return {row["key"] for row in (await client.get(f"{base}/suggested-roles", headers=headers)).json()}

    assert await offered() == {"field_worker"}
    hidden = await client.post(f"{base}/suggested-roles/protection_officer", headers=headers)
    assert _refusal(hidden) == (404, "error.rbac.suggested_role_not_found")

    await sync_to_async(switch_modules)(charity, orphans=True, volunteers=True)
    assert await offered() == {"field_worker", "child_case_worker", "protection_officer", "volunteer_coordinator"}
    assert (await client.post(f"{base}/suggested-roles/protection_officer", headers=headers)).status_code == 201
    again = await client.post(f"{base}/suggested-roles/protection_officer", headers=headers)
    assert _refusal(again) == (409, "error.rbac.suggested_role_exists")


async def test_a_suggested_role_is_no_way_around_the_grant_rules(client, charity, base, admin_user, role_manager):
    await sync_to_async(switch_modules)(charity, orphans=True)
    # Admins hold no protection permission, so they cannot make the role that reads the sealed concerns.
    refused = await client.post(f"{base}/suggested-roles/protection_officer", headers=auth_headers(admin_user))
    assert _refusal(refused) == (403, UNHELD)
    refused = await client.post(f"{base}/suggested-roles/field_worker", headers=auth_headers(role_manager))
    assert _refusal(refused) == (403, ABOVE)
    assert not await Role.objects.filter(charity=charity, name__in=["Protection officer", "Field worker"]).aexists()


# ── The access history ───────────────────────────────────────────────────────


async def test_the_access_history_is_for_those_who_manage_the_team(
    client, charity, base, owner_user, member_user, member_membership, make_user
):
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", "roles.view")
    role = await _role(charity, "Readers", 5, "roles.view")
    body = {"membership_id": str(member_membership.pk), "role_id": str(role.pk)}
    await client.post(f"{base}/assign-role", json=body, headers=auth_headers(owner_user))

    everything = await client.get(f"{base}/audit", headers=auth_headers(owner_user))
    assert [row["target_user_id"] for row in everything.json()] == [str(member_user.pk)]
    assert (await client.get(f"{base}/audit", headers=auth_headers(reader))).status_code == 403
    one = {"membership_id": str(member_membership.pk)}
    assert (await client.get(f"{base}/audit", params=one, headers=auth_headers(reader))).status_code == 403
    own = await client.get(f"{base}/audit", params=one, headers=auth_headers(member_user))
    assert (own.status_code, len(own.json())) == (200, 1)
    assert await AuditLog.objects.filter(charity=charity).acount() == 1
