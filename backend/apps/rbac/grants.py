"""
What a person may do to a role.

`roles.create` / `roles.edit` / `roles.delete` say *that* someone manages roles; these rules bound *how far*:
nobody hands out authority they do not have themselves. Owners (`Membership.is_owner`) are not bound.
"""

from apps.rbac.models import Permission, Role, RoleAssignment

CANNOT_GRANT_UNHELD = "error.rbac.cannot_grant_unheld"
ROLE_ABOVE_ACTOR = "error.rbac.role_above_actor"
CANNOT_EDIT_OWN_ROLE = "error.rbac.cannot_edit_own_role"
OWNER_ONLY_ROLE = "error.rbac.owner_only_role"
HIERARCHY_VIOLATION = "error.role.hierarchy_violation"
UNKNOWN_PERMISSION = "error.role.unknown_permission"

# Custom roles stay under the Owner system role (100), whoever creates them.
MAX_CUSTOM_LEVEL = 99

# Changing these changes what the organization's administrators can do, so it is the owner's call alone,
# whatever level a custom role has been given.
OWNER_ONLY_SYSTEM_ROLES = frozenset({"Owner", "Admin"})


class RoleChangeRefused(Exception):
    """A role write beyond the actor's own authority. `code` is the API error code."""

    def __init__(self, code: str, status_code: int = 403):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _is_owner(actor, charity) -> bool:
    from apps.rbac.services import RBACService

    return RBACService.is_owner(actor, charity)


def _level(actor, charity) -> int:
    from apps.rbac.services import RBACService

    return RBACService.get_highest_hierarchy_level(actor, charity)


def _ensure_holds(actor, charity, codenames) -> None:
    """Only ever reached for a non-owner (owners return before)."""
    from apps.rbac.services import RBACService

    wanted = set(codenames)
    if wanted and not wanted <= RBACService.get_user_permissions(actor, charity):
        raise RoleChangeRefused(CANNOT_GRANT_UNHELD)


def ensure_known(codenames) -> None:
    """A name that is no permission is refused, never left out in silence."""
    wanted = set(codenames)
    if wanted and Permission.objects.filter(codename__in=wanted).count() != len(wanted):
        raise RoleChangeRefused(UNKNOWN_PERMISSION, status_code=400)


def ensure_may_create(actor, charity, *, level: int, codenames=()) -> None:
    """A new role sits strictly below its creator and holds nothing the creator lacks."""
    if _is_owner(actor, charity):
        return
    if level >= _level(actor, charity):
        raise RoleChangeRefused(ROLE_ABOVE_ACTOR)
    _ensure_holds(actor, charity, codenames)


def ensure_may_edit(actor, role: Role, *, level: int | None = None, codenames=None) -> None:
    """Any edit of `role`; `level` / `codenames` are the new values when the edit changes them.

    Taking a permission away needs only the right to edit the role; adding one needs the actor to hold it.
    """
    charity = role.charity
    if _is_owner(actor, charity):
        return
    if role.is_system and role.name in OWNER_ONLY_SYSTEM_ROLES:
        raise RoleChangeRefused(OWNER_ONLY_ROLE)
    actor_level = _level(actor, charity)
    if role.hierarchy_level >= actor_level:
        # A held role at the actor's level is their own highest role: say so. A lower role they also hold (most
        # Admins hold Member too) is edited like any other; the grant ceiling keeps it from gaining them anything.
        own = RoleAssignment.objects.filter(role=role, membership__user=actor).exists()
        raise RoleChangeRefused(CANNOT_EDIT_OWN_ROLE if own else ROLE_ABOVE_ACTOR)
    if level is not None and level >= actor_level:
        raise RoleChangeRefused(ROLE_ABOVE_ACTOR)
    if codenames is not None:
        already = set(role.permissions.values_list("codename", flat=True))
        _ensure_holds(actor, charity, set(codenames) - already)


def ensure_may_delete(actor, role: Role) -> None:
    """Deleting a role takes it from everyone who holds it: only roles strictly below the actor."""
    charity = role.charity
    if not _is_owner(actor, charity) and role.hierarchy_level >= _level(actor, charity):
        raise RoleChangeRefused(ROLE_ABOVE_ACTOR)


def default_role_permissions(charity) -> set[str]:
    """What the organization's default role holds right now: what everyone on its staff is meant to have.

    The one role a roleless invitation gives (the same lookup as the join), never a union of several.
    """
    default = Role.objects.filter(charity=charity, is_default=True).first()
    return set(default.permissions.values_list("codename", flat=True)) if default else set()


def ensure_may_hand_out(actor, role: Role) -> None:
    """Assigning `role` to a member, or inviting someone with it: below the actor's level, nothing they lack.

    The default role's permissions do not count: they are every staff member's baseline, so anyone who may invite or
    assign can hand out the default role, and for any other role only what it holds beyond that baseline must be the
    actor's own. Only here: creating and editing roles have no such allowance, so a permission enters the default role
    only through someone who holds it (or the owner).
    """
    charity = role.charity
    if _is_owner(actor, charity):
        return
    ensure_may_take_away(actor, role)
    wanted = set(role.permissions.values_list("codename", flat=True))
    _ensure_holds(actor, charity, wanted - default_role_permissions(charity))


def ensure_may_take_away(actor, role: Role) -> None:
    """Nobody but the owner gives or takes a role at or above their own level."""
    charity = role.charity
    if not _is_owner(actor, charity) and role.hierarchy_level >= _level(actor, charity):
        raise RoleChangeRefused(HIERARCHY_VIOLATION)
