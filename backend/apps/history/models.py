"""One row per change to a tracked record: who, when, through what, and the values.

`changes` holds only what changed on an update ({field: {"old", "new"}}); a create
or delete keeps the whole record in `snapshot` so it can be shown and undone.
Sensitive personal fields are never stored. They appear in `hidden_fields` only, so the
history says that they changed but not to what.
"""

import uuid

from django.conf import settings
from django.db import models

from apps.history.context import Source


class ChangeLog(models.Model):
    class Action(models.TextChoices):
        CREATE = "create", "Created"
        UPDATE = "update", "Updated"
        DELETE = "delete", "Deleted"
        RESTORE = "restore", "Restored"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="change_logs")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    source = models.CharField(max_length=16, choices=Source.CHOICES, default=Source.USER)
    label = models.CharField(max_length=100, blank=True, default="")
    # Everything one request or import wrote shares this id, so it can be undone together.
    request_id = models.UUIDField(db_index=True)

    module = models.CharField(max_length=32)
    model_label = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64)
    object_repr = models.CharField(max_length=255, blank=True, default="")
    action = models.CharField(max_length=10, choices=Action.choices)
    # A soft delete/restore (is_deleted flipped) rather than a removed row.
    soft = models.BooleanField(default=False)
    changes = models.JSONField(default=dict, blank=True)
    snapshot = models.JSONField(null=True, blank=True)
    hidden_fields = models.JSONField(default=list, blank=True)

    # The record this one belongs to (a document → its volunteer), for per-record history.
    root_model = models.CharField(max_length=64, blank=True, default="")
    root_id = models.CharField(max_length=64, blank=True, default="")
    root_repr = models.CharField(max_length=255, blank=True, default="")

    revertable = models.BooleanField(default=True)
    reverted_at = models.DateTimeField(null=True, blank=True)
    reverted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    revert_of = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["charity", "-created_at"]),
            models.Index(fields=["charity", "root_model", "root_id"]),
            models.Index(fields=["charity", "model_label", "object_id"]),
        ]

    def __str__(self):
        return f"{self.action} {self.model_label}:{self.object_id}"
