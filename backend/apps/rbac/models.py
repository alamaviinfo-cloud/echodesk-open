import uuid

from django.conf import settings
from django.db import models


class PermissionCategory(models.Model):
    """Groups permissions into logical categories (e.g., Beneficiary Management, Surveys)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        verbose_name_plural = "permission categories"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Permission(models.Model):
    """
    A system-wide permission definition.

    Permissions are global (not per-charity). Each charity decides which
    permissions to assign to its roles.

    Examples:
        - beneficiaries.view, beneficiaries.create, beneficiaries.edit
        - surveys.view, surveys.manage
        - members.invite, members.manage
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codename = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        PermissionCategory,
        on_delete=models.CASCADE,
        related_name="permissions",
    )

    class Meta:
        ordering = ["category__sort_order", "codename"]

    def __str__(self):
        return f"{self.codename} ({self.name})"


class Role(models.Model):
    """
    A role within a specific charity.

    Each charity defines its own roles with its own set of permissions.
    Roles are scoped to a single charity — Charity A's "Manager" is
    completely independent from Charity B's "Manager".

    The `is_system` flag marks roles that are auto-created for every charity
    (e.g., Owner, Admin) and cannot be deleted.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="roles",
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        related_name="roles",
    )
    is_system = models.BooleanField(
        default=False,
        help_text="System roles are auto-created and cannot be deleted.",
    )
    is_default = models.BooleanField(
        default=False,
        help_text="New members get this role automatically.",
    )
    hierarchy_level = models.IntegerField(
        default=0,
        help_text="Higher = more authority. Used for permission escalation checks.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("charity", "name")
        ordering = ["-hierarchy_level", "name"]

    def __str__(self):
        return f"{self.name} @ {self.charity}"

    def has_permission(self, codename: str) -> bool:
        return self.permissions.filter(codename=codename).exists()


class RoleAssignment(models.Model):
    """
    Assigns a role to a membership (user + charity pair).

    A user can have multiple roles within the same charity.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey(
        "tenants.Membership",
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="role_assignments_made",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("membership", "role")
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"{self.membership.user} → {self.role.name}"


class AuditLog(models.Model):
    """Tracks RBAC changes for compliance and debugging."""

    class Action(models.TextChoices):
        ROLE_CREATED = "role_created", "Role Created"
        ROLE_DELETED = "role_deleted", "Role Deleted"
        PERMISSION_GRANTED = "permission_granted", "Permission Granted"
        PERMISSION_REVOKED = "permission_revoked", "Permission Revoked"
        ROLE_ASSIGNED = "role_assigned", "Role Assigned"
        ROLE_UNASSIGNED = "role_unassigned", "Role Unassigned"
        MEMBER_SUSPENDED = "member_suspended", "Member Suspended"
        MEMBER_ACTIVATED = "member_activated", "Member Activated"
        MEMBER_REMOVED = "member_removed", "Member Removed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_actions",
    )
    action = models.CharField(max_length=50, choices=Action.choices)
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_targets",
    )
    target_role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.action}] by {self.actor} @ {self.charity}"
