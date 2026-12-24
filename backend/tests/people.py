"""Helpers for tests about who may do what: a member with exactly the given permissions, and modules switched on."""

from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import RefreshTokenFamily
from apps.modules import gate
from apps.orphans import stepup
from apps.orphans.models import OrphanStepUp
from apps.rbac.models import Permission, Role, RoleAssignment
from apps.tenants.models import Membership
from tests.conftest import sign_in_id


def member_with(charity, make_user, email: str, *codenames: str):
    """An active member whose one role holds exactly these permissions."""
    user = make_user(email=email)
    membership = Membership.objects.create(user=user, charity=charity, status=Membership.Status.ACTIVE)
    role = Role.objects.create(charity=charity, name=f"Role of {email}", hierarchy_level=20)
    set_permissions(role, *codenames)
    RoleAssignment.objects.create(membership=membership, role=role)
    return user


def set_permissions(role, *codenames: str) -> None:
    found = Permission.objects.filter(codename__in=codenames)
    unknown = set(codenames) - {permission.codename for permission in found}
    assert not unknown, f"unknown permissions: {unknown}"
    role.permissions.set(found)


def role_of(user, charity):
    return Role.objects.get(charity=charity, name=f"Role of {user.email}")


def switch_modules(charity, **choices: bool) -> None:
    charity.module_choices = {**(charity.module_choices or {}), **choices}
    charity.save(update_fields=["module_choices"])
    gate.invalidate(charity.id)


def sign_in(user) -> None:
    """The living sign-in that `auth_headers` names: the orphan section can only be unlocked on one that exists."""
    RefreshTokenFamily.objects.get_or_create(
        id=sign_in_id(user), defaults={"user": user, "expires_at": timezone.now() + timedelta(days=1)}
    )


def unlock_orphans(user, charity) -> None:
    """The orphan section open on that sign-in, as after `POST /orphans/step-up` with the right password."""
    sign_in(user)
    now = timezone.now()
    OrphanStepUp.objects.update_or_create(
        user=user,
        charity=charity,
        session_ref=str(sign_in_id(user)),
        defaults={"method": "password", "verified_at": now, "expires_at": now + timedelta(minutes=stepup.MINUTES)},
    )
