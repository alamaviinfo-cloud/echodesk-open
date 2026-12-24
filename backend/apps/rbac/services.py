"""
RBAC service layer — central place for permission checks and role management.
"""

import logging

from django.db import transaction
from django.db.models import Q

from apps.rbac import grants
from apps.rbac.models import AuditLog, Permission, Role, RoleAssignment
from apps.tenants.models import Charity, Membership

STAFF_ROLE = "Staff"
ADMIN_ROLE = "Admin"
# What everyone on the staff has: the default role of a new organization.
STAFF_TEMPLATE = (
    "surveys.collect", "tasks.view", "files.view", "teams.view", "members.view", "charity.view",
)  # fmt: skip
# Member is Staff plus day-to-day field work: households, assessments and volunteers. Both are counted lists, never
# "every *.view", so a new view permission reaches them only when someone adds it here.
MEMBER_TEMPLATE = (
    *STAFF_TEMPLATE, "volunteers.view", "beneficiaries.view", "assessments.view", "assessments.collect",
)  # fmt: skip

# Children's identity, health and protection records, and the special-category groups and sensitive export of household
# assessments, are for a narrow group the organization names: the owner holds them, an Admin only when given them.
NOT_FOR_ADMIN = (
    "orphans.identity", "orphans.health", "orphans.protection",
    "assessments.view_identity", "assessments.view_health", "assessments.view_protection",
    "assessments.export_sensitive",
)  # fmt: skip

logger = logging.getLogger(__name__)


class RBACService:
    """Handles all RBAC operations: permission checks, role management, auditing."""

    # ── Permission checks ──

    @staticmethod
    def get_user_permissions(user, charity: Charity) -> set[str]:
        """Return all permission codenames a user has within a charity.

        Owners implicitly hold every permission (they bypass permission checks
        everywhere), so surface the full catalog for them. Otherwise the UI would
        hide modules whose permissions were seeded after the owner's role was
        created — a role's assignment is only a point-in-time snapshot.
        """
        if RBACService.is_owner(user, charity):
            return set(Permission.objects.values_list("codename", flat=True))
        return set(
            Permission.objects.filter(
                roles__assignments__membership__user=user,
                roles__assignments__membership__charity=charity,
                roles__assignments__membership__status=Membership.Status.ACTIVE,
            ).values_list("codename", flat=True)
        )

    @staticmethod
    def has_permission(user, charity: Charity, codename: str) -> bool:
        """Check if a user has a specific permission within a charity."""
        return RBACService.has_any_permission(user, charity, [codename])

    @staticmethod
    def has_any_permission(user, charity: Charity, codenames: list[str]) -> bool:
        if not hasattr(user, "id") or not codenames:
            return False
        return RoleAssignment.objects.filter(
            membership__user=user,
            membership__charity=charity,
            membership__status=Membership.Status.ACTIVE,
            role__permissions__codename__in=codenames,
        ).exists()

    @staticmethod
    def is_owner(user, charity: Charity) -> bool:
        """The organization's own owner. A platform admin (superuser) is not one."""
        return Membership.objects.filter(
            user=user, charity=charity, is_owner=True, status=Membership.Status.ACTIVE
        ).exists()

    @staticmethod
    def is_owner_or_admin(user, charity: Charity) -> bool:
        """The owner, or an active member holding the Admin system role."""
        if RBACService.is_owner(user, charity):
            return True
        return RoleAssignment.objects.filter(
            membership__user=user,
            membership__charity=charity,
            membership__status=Membership.Status.ACTIVE,
            role__is_system=True,
            role__name=ADMIN_ROLE,
        ).exists()

    @staticmethod
    def get_user_roles(user, charity: Charity) -> list[Role]:
        return list(
            Role.objects.filter(
                assignments__membership__user=user,
                assignments__membership__charity=charity,
                assignments__membership__status=Membership.Status.ACTIVE,
            ).distinct()
        )

    @staticmethod
    def get_highest_hierarchy_level(user, charity: Charity) -> int:
        return max((role.hierarchy_level for role in RBACService.get_user_roles(user, charity)), default=-1)

    # ── Role management ──

    @staticmethod
    def create_role(charity: Charity, actor, *, name: str, codenames: list[str], **fields) -> Role:
        """A person creates a role with its permissions: refused as a whole (`RoleChangeRefused`) or written whole."""
        with transaction.atomic():
            grants.ensure_known(codenames)
            grants.ensure_may_create(actor, charity, level=fields.get("hierarchy_level", 0), codenames=codenames)
            role = Role.objects.create(charity=charity, name=name, **fields)
            AuditLog.objects.create(
                charity=charity,
                actor=actor,
                action=AuditLog.Action.ROLE_CREATED,
                target_role=role,
                details={"role_name": name},
            )
            if codenames:
                RBACService._set_role_permissions(role, codenames, actor)
        return role

    @staticmethod
    def update_role(role: Role, actor, *, fields: dict, codenames: list[str] | None = None) -> Role:
        """A person edits a role (`fields`: name / description / hierarchy_level; `codenames`: the new permission
        set, None = unchanged): refused as a whole (`RoleChangeRefused`) or written whole."""
        with transaction.atomic():
            # Locked so the "does the role already hold it" answer cannot change under the check.
            role = Role.objects.select_for_update().get(pk=role.pk)
            grants.ensure_known(codenames or ())
            grants.ensure_may_edit(actor, role, level=fields.get("hierarchy_level"), codenames=codenames)
            if fields:
                for field, value in fields.items():
                    setattr(role, field, value)
                role.save()
            if codenames is not None:
                RBACService._set_role_permissions(role, codenames, actor)
        return role

    @staticmethod
    def assign_role(membership: Membership, role: Role, actor) -> RoleAssignment:
        """A person gives a member a role, bounded by `apps.rbac.grants` (`RoleChangeRefused`)."""
        with transaction.atomic():
            grants.ensure_may_hand_out(actor, role)
            assignment, created = RoleAssignment.objects.get_or_create(
                membership=membership,
                role=role,
                defaults={"assigned_by": actor},
            )
            if created:
                AuditLog.objects.create(
                    charity=membership.charity,
                    actor=actor,
                    action=AuditLog.Action.ROLE_ASSIGNED,
                    target_user=membership.user,
                    target_role=role,
                )
        return assignment

    @staticmethod
    def unassign_role(membership: Membership, role: Role, actor) -> None:
        with transaction.atomic():
            grants.ensure_may_take_away(actor, role)
            deleted, _ = RoleAssignment.objects.filter(membership=membership, role=role).delete()
            if deleted:
                AuditLog.objects.create(
                    charity=membership.charity,
                    actor=actor,
                    action=AuditLog.Action.ROLE_UNASSIGNED,
                    target_user=membership.user,
                    target_role=role,
                )

    @staticmethod
    def delete_role(role: Role, actor) -> None:
        """Delete a (non-system) role; its assignments go with it."""
        with transaction.atomic():
            # Checked on the locked row: its level cannot be raised between the check and the delete.
            role = Role.objects.select_for_update().get(pk=role.pk)
            grants.ensure_may_delete(actor, role)
            AuditLog.objects.create(
                charity_id=role.charity_id,
                actor=actor,
                action=AuditLog.Action.ROLE_DELETED,
                details={"role_name": role.name},
            )
            role.delete()

    @staticmethod
    def _set_role_permissions(role: Role, codenames: list[str], actor) -> None:
        old = set(role.permissions.values_list("codename", flat=True))
        new = set(codenames)
        role.permissions.set(Permission.objects.filter(codename__in=new))
        for action, changed in (
            (AuditLog.Action.PERMISSION_GRANTED, new - old),
            (AuditLog.Action.PERMISSION_REVOKED, old - new),
        ):
            if changed:
                AuditLog.objects.create(
                    charity=role.charity,
                    actor=actor,
                    action=action,
                    target_role=role,
                    details={"permissions": sorted(changed)},
                )

    # ── System roles ──

    # Name → description and level. The permissions each role gets are in `_system_role_permissions`.
    SYSTEM_ROLE_DEFINITIONS = {
        "Owner": {"description": "Full access to all organization features", "hierarchy_level": 100},
        ADMIN_ROLE: {"description": "Administrative access", "hierarchy_level": 80},
        "Manager": {"description": "Day-to-day operational management", "hierarchy_level": 60},
        "Member": {"description": "Staff with field work", "hierarchy_level": 10},
        STAFF_ROLE: {"description": "Staff (default role)", "hierarchy_level": 10},
    }

    @staticmethod
    def _system_role_permissions() -> dict:
        """Permission queryset each system role should hold, keyed by role name."""
        all_permissions = Permission.objects.all()
        return {
            "Owner": all_permissions,
            ADMIN_ROLE: all_permissions.exclude(codename__in=NOT_FOR_ADMIN),
            # Sensitive survey answers and assessment fields, child files, member and role changes stay with Admin/Owner.
            "Manager": all_permissions.filter(
                Q(codename__endswith=".view")
                | Q(codename__startswith="volunteers.")
                | Q(codename__startswith="tasks.")
                | Q(codename__startswith="beneficiaries.")
                | Q(codename__startswith="files.")
                | Q(
                    codename__in=[
                        "history.view_all",
                        "surveys.manage",
                        "surveys.collect",
                        "assessments.manage",
                        "assessments.collect",
                    ]
                )
            ),
            "Member": all_permissions.filter(codename__in=MEMBER_TEMPLATE),
            STAFF_ROLE: all_permissions.filter(codename__in=STAFF_TEMPLATE),
        }

    @staticmethod
    def create_default_roles(charity: Charity) -> dict[str, Role]:
        """The system roles of a new organization, keyed by name; Staff is its default role."""
        role_perms = RBACService._system_role_permissions()
        roles = {}
        with transaction.atomic():
            for name, meta in RBACService.SYSTEM_ROLE_DEFINITIONS.items():
                role = Role.objects.create(
                    charity=charity, name=name, is_system=True, is_default=name == STAFF_ROLE, **meta
                )
                role.permissions.set(role_perms[name])
                roles[name] = role
        return roles

    @staticmethod
    def sync_system_role_permissions(charity: Charity) -> int:
        """Re-apply the permission templates to an organization's system roles, and add a system role it misses.

        `create_default_roles` runs only when an organization is created, so permissions seeded later reach the others
        through this. Idempotent. Returns the number of system roles updated.
        """
        role_perms = RBACService._system_role_permissions()
        updated = 0
        with transaction.atomic():
            for name, meta in RBACService.SYSTEM_ROLE_DEFINITIONS.items():
                role = Role.objects.filter(charity=charity, is_system=True, name=name).first()
                if role is None:
                    if Role.objects.filter(charity=charity, name__iexact=name).exists():
                        # Never overwrite an organization's own role: this one is created once that one is renamed.
                        logger.warning(
                            "rbac: system role %r not created in charity %s: a custom role has that name",
                            name,
                            charity.pk,
                        )
                        continue
                    # Created unassigned and never the default: nobody's access changes by the sync.
                    role = Role.objects.create(charity=charity, name=name, is_system=True, **meta)
                role.permissions.set(role_perms[name])
                updated += 1
        return updated
