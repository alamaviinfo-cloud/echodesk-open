"""Suggested roles: a module offers a ready role, an organization creates it.

A suggestion is a catalog entry, not data: nothing is created by itself and nobody is assigned it. An organization sees
a suggestion only while its module is on. A person who may create roles there creates it on demand through `create`,
which is `RBACService.create_role` with the person as actor, so the usual limits apply: a non-owner creates it only
below their own level and only when they hold every permission in it. The child protection roles hold permissions the
Admin role lacks, so only the owner can create them.
"""

from dataclasses import dataclass

from django.db import IntegrityError, transaction

from apps.modules import gate
from apps.rbac.grants import RoleChangeRefused
from apps.rbac.models import Role
from apps.rbac.services import RBACService

SUGGESTED_ROLE_NOT_FOUND = "error.rbac.suggested_role_not_found"
SUGGESTED_ROLE_EXISTS = "error.rbac.suggested_role_exists"


@dataclass(frozen=True)
class RoleSpec:
    name: str
    description: str
    hierarchy_level: int
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class SuggestedRole:
    key: str
    # The module that offers it (`apps.modules.catalog`): listed and created only while it is on.
    module: str
    role: RoleSpec


SUGGESTED_ROLES: tuple[SuggestedRole, ...] = (
    SuggestedRole(
        "field_worker",
        "beneficiaries",
        RoleSpec(
            "Field worker",
            "Registers households and fills assessments in the field",
            20,
            (
                "beneficiaries.view",
                "beneficiaries.create",
                "beneficiaries.edit",
                "assessments.view",
                "assessments.collect",
            ),
        ),
    ),
    SuggestedRole(
        "child_case_worker",
        "orphans",
        RoleSpec(
            "Child case worker",
            "Follows up the child files they are responsible for; no identity, health or protection records",
            30,
            ("orphans.program", "orphans.edit_assigned", "beneficiaries.view", "tasks.view", "tasks.manage"),
        ),
    ),
    SuggestedRole(
        "protection_officer",
        "orphans",
        RoleSpec(
            "Protection officer",
            "Reads and handles the sealed protection concerns of children",
            50,
            (
                "orphans.program",
                "orphans.protection",
                "beneficiaries.view",
                "assessments.view",
                "assessments.view_protection",
            ),
        ),
    ),
    SuggestedRole(
        "volunteer_coordinator",
        "volunteers",
        RoleSpec(
            "Volunteer coordinator",
            "Volunteers and their applications; no sensitive fields",
            40,
            (
                "volunteers.view",
                "volunteers.create",
                "volunteers.edit",
                "volunteers.change_status",
                "tasks.view",
                "tasks.manage",
            ),
        ),
    ),
)
_BY_KEY = {entry.key: entry for entry in SUGGESTED_ROLES}


def offered_for(charity_id) -> list[SuggestedRole]:
    """The suggestions this organization may create now: those whose module is on."""
    modules = gate.charity_access_sync(charity_id).modules
    return [entry for entry in SUGGESTED_ROLES if entry.module in modules]


def existing_role(charity_id, entry: SuggestedRole) -> Role | None:
    """The organization's role already carrying the suggestion's name, any case. Its permissions may differ from the
    suggestion's: callers show them, not the catalog's."""
    return (
        Role.objects.filter(charity_id=charity_id, name__iexact=entry.role.name).prefetch_related("permissions").first()
    )


def create(charity, actor, key: str) -> Role:
    """`actor` creates suggestion `key` as a role of `charity` (unassigned); refused whole (`RoleChangeRefused`).

    404 for an unknown key and for one the organization is not offered (module off). 409 when a role of that name
    exists. Otherwise the 403 of the grant rules (a non-owner: below their level, holding every permission).
    """
    entry = _BY_KEY.get(key)
    if entry is None or entry not in offered_for(charity.pk):
        raise RoleChangeRefused(SUGGESTED_ROLE_NOT_FOUND, 404)
    if existing_role(charity.pk, entry) is not None:
        raise RoleChangeRefused(SUGGESTED_ROLE_EXISTS, 409)
    spec = entry.role
    try:
        with transaction.atomic():
            return RBACService.create_role(
                charity,
                actor,
                name=spec.name,
                description=spec.description,
                hierarchy_level=spec.hierarchy_level,
                codenames=list(spec.permissions),
            )
    except IntegrityError:  # two clicks at once: the unique (charity, name) decides
        raise RoleChangeRefused(SUGGESTED_ROLE_EXISTS, 409) from None
