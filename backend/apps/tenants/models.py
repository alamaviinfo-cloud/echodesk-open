import uuid

from django.conf import settings
from django.db import models

from apps.tenants.organization import (
    DEFAULT_TIMEZONE,
    LOCALES,
    validate_module_choices,
    validate_primary_color,
    validate_timezone,
)


class Charity(models.Model):
    """An organization: the tenant in this multi-tenant system."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    logo = models.ImageField(upload_to="charities/logos/", blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    base_currency = models.ForeignKey(
        "currencies.Currency",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="base_charities",
    )
    is_active = models.BooleanField(default=True)
    # Public forms link their privacy notice here when set.
    privacy_policy_url = models.URLField(blank=True)
    timezone = models.CharField(max_length=64, default=DEFAULT_TIMEZONE, validators=[validate_timezone])
    default_locale = models.CharField(max_length=5, choices=[(code, code) for code in LOCALES], default="en")
    # The organization's brand color (#RRGGBB); blank = the product's default theme.
    primary_color = models.CharField(max_length=7, blank=True, default="", validators=[validate_primary_color])
    # The organization's own module on/off (module key → bool) on top of the defaults (`apps.modules.catalog`).
    module_choices = models.JSONField(default=dict, blank=True, validators=[validate_module_choices])

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_charities",
    )

    class Meta:
        verbose_name_plural = "charities"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CharityProfile(models.Model):
    """Extended organization details: address and contact person. Edited in the settings."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.OneToOneField(
        Charity,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    # Address
    city = models.CharField(max_length=255, blank=True)
    postcode = models.CharField(max_length=50, blank=True)
    country = models.CharField(max_length=255, blank=True)

    # Contact Person
    contact_person = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    contact_title = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile for {self.charity}"


class Membership(models.Model):
    """Links a user to a charity. A user can belong to multiple charities."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    charity = models.ForeignKey(
        Charity,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_owner = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)
    # Last authenticated request in this charity (throttled).
    last_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("user", "charity")
        ordering = ["-joined_at"]

    def __str__(self):
        return f"{self.user} @ {self.charity}"


class Invitation(models.Model):
    """Invite a user to join a charity."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        Charity,
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    email = models.EmailField()
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_invitations",
    )
    role = models.ForeignKey(
        "rbac.Role",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invitations",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    # Set only by the platform admin's owner invitation: accepting makes the person the organization's owner.
    grants_ownership = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    # SHA-256 of the link's token (`apps.tenants.invitation_tokens`): the token is random, sent only in the e-mail
    # and never stored or listed; the id is not a credential.
    token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    # The current link was handed to the sender (`invitation_tokens.fresh_link` / `inviter_link`), not only e-mailed
    # to this address: signing up through it does not prove the mailbox, so the account starts unverified.
    link_handed_out = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invite {self.email} → {self.charity}"

    @property
    def inviter_name(self) -> str:
        return self.invited_by.full_name if self.invited_by_id else ""
