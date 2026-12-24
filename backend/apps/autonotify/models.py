"""Automatic notifications: the organization's rule overrides, its settings, and the send log.

Built-in rules live in code (`apps/<app>/autonotify.py`); a row here only holds what an organization changed —
never anyone's personal data. The send log is the dedupe key (a rule reaches a person for a record at most once per
channel and occurrence) and the history of what went out; addresses stay in the mailer's own log.
"""

import uuid
from datetime import time

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

DEFAULT_QUIET_START = time(21, 0)
DEFAULT_QUIET_END = time(9, 0)
DEFAULT_DAILY_CAP = 1000
MAX_DAILY_CAP = 100_000


class AutoNotifyRule(models.Model):
    """An organization's change to one built-in rule, org-wide or for one record (`scope`, e.g. one application form).

    A null field inherits: the org-wide row from the built-in rule, a scoped row from the org-wide one."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="autonotify_rules")
    rule_key = models.CharField(max_length=80)
    # "" + "" = the whole organization; else a record kind key and the record's id ("applications.form", "<uuid>").
    scope_kind = models.CharField(max_length=60, blank=True, default="")
    scope_id = models.CharField(max_length=64, blank=True, default="")
    enabled = models.BooleanField(null=True, blank=True)
    offset_minutes = models.IntegerField(null=True, blank=True)
    channels = models.JSONField(null=True, blank=True)
    # {"tr": {"subject": "…", "body": "…"}, …}: only the languages and fields staff rewrote.
    templates = models.JSONField(default=dict, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "rule_key", "scope_kind", "scope_id"], name="autonotify_rule_one_per_scope"
            )
        ]

    def __str__(self):
        scope = f" @{self.scope_kind}:{self.scope_id}" if self.scope_kind else ""
        return f"{self.rule_key}{scope}"

    @property
    def scope(self) -> str:
        return f"{self.scope_kind}:{self.scope_id}" if self.scope_kind else ""


class AutoNotifySettings(models.Model):
    """One per organization: quiet hours (its own time zone), the daily cap, the sender label and reply address."""

    charity = models.OneToOneField("tenants.Charity", on_delete=models.CASCADE, related_name="autonotify_settings")
    quiet_hours_enabled = models.BooleanField(default=True)
    quiet_start = models.TimeField(default=DEFAULT_QUIET_START)
    quiet_end = models.TimeField(default=DEFAULT_QUIET_END)
    # Reminder sends per local day (transactional ones never count and never wait).
    daily_cap = models.PositiveIntegerField(
        default=DEFAULT_DAILY_CAP, validators=[MinValueValidator(1), MaxValueValidator(MAX_DAILY_CAP)]
    )
    # The From display name ("" = the organization's name) and Reply-To of its automatic e-mails.
    sender_name = models.CharField(max_length=80, blank=True, default="")
    reply_to = models.EmailField(blank=True, default="")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"autonotify settings of {self.charity_id}"


class AutoNotifySend(models.Model):
    """One rule × record × person × channel × occurrence: the dedupe key and the send log (ids only)."""

    class Status(models.TextChoices):
        DEFERRED = "deferred", "Deferred"  # waiting out quiet hours or the daily cap until `due_at`
        QUEUED = "queued", "Queued"  # handed to the mailer (its own row says whether it was delivered)
        SENT = "sent", "Sent"  # a bell, written at once
        SKIPPED = "skipped", "Skipped"
        FAILED = "failed", "Failed"

    class Reason(models.TextChoices):
        NONE = "", "—"
        QUIET_HOURS = "quiet_hours", "Quiet hours"
        DAILY_CAP = "daily_cap", "Daily cap"
        OPTED_OUT = "opted_out", "Opted out"
        NO_CONSENT = "no_consent", "No consent"
        NO_ADDRESS = "no_address", "No address"
        TOO_LATE = "too_late", "Too late"
        RULE_OFF = "rule_off", "Rule turned off"
        MODULE_OFF = "module_off", "Module turned off"
        GONE = "gone", "Record or person gone"
        RENDER_ERROR = "render_error", "Could not be written"
        ERROR = "error", "Kept failing"  # a waiting send whose record could not be read again, several times

    id = models.BigAutoField(primary_key=True)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="autonotify_sends")
    rule_key = models.CharField(max_length=80)
    record_kind = models.CharField(max_length=60)
    record_id = models.CharField(max_length=64)
    recipient_ref = models.CharField(max_length=120)
    channel = models.CharField(max_length=10)
    # "" for most rules; a change notice fired again for a new change names it ("documents:2030-01-02T09:00:00").
    occurrence = models.CharField(max_length=64, blank=True, default="")
    category = models.CharField(max_length=16)
    status = models.CharField(max_length=10, choices=Status.choices)
    reason = models.CharField(max_length=16, choices=Reason.choices, blank=True, default="")
    locale = models.CharField(max_length=5, blank=True, default="")
    # When it may go (a deferred send: the end of quiet hours / the next day), when it first became due, and the
    # latest useful moment (after it a waiting send is skipped as too late).
    due_at = models.DateTimeField()
    first_due_at = models.DateTimeField()
    latest_at = models.DateTimeField(null=True, blank=True)
    # When it was handed to the channel (counts against the daily cap).
    sent_at = models.DateTimeField(null=True, blank=True)
    email = models.ForeignKey(
        "mailer.OutboundEmail", on_delete=models.SET_NULL, null=True, blank=True, related_name="autonotify_sends"
    )
    # Failed tries of a deferred send (its module raised); it waits longer after each and fails after a few.
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "rule_key", "record_id", "recipient_ref", "channel", "occurrence"],
                name="autonotify_send_once",
            )
        ]
        indexes = [
            models.Index(fields=["status", "due_at"], name="autonotify_due_idx"),
            models.Index(fields=["charity", "-created_at"], name="autonotify_log_idx"),
            models.Index(fields=["charity", "category", "sent_at"], name="autonotify_cap_idx"),
            models.Index(fields=["charity", "record_kind", "record_id"], name="autonotify_record_idx"),
        ]

    def __str__(self):
        return f"{self.rule_key} {self.record_id} → {self.recipient_ref} ({self.channel}, {self.status})"


class AutoNotifyOptOut(models.Model):
    """An address that wants no reminders from this organization. Only a keyed hash of the address is kept
    (`apps.autonotify.optouts`)."""

    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="autonotify_opt_outs")
    address_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["charity", "address_hash"], name="autonotify_opt_out_once")]

    def __str__(self):
        return f"opt-out {self.address_hash[:8]} of {self.charity_id}"
