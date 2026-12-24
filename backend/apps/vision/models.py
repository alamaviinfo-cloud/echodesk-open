"""What reading images with the AI model costs: one row per call, never what was sent or read."""

import uuid

from django.db import models


class VisionUsage(models.Model):
    """One call to the model. The row is written before the call and holds the most the call can cost, so calls in
    progress count against the monthly caps; the real cost replaces it when the answer is in."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        OK = "ok", "Read"
        UNREADABLE = "unreadable", "No usable answer"
        FAILED = "failed", "Call failed"
        INTERRUPTED = "interrupted", "Interrupted"

    # Chosen by the caller, so that an interrupted call can be found again.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Kept when the organization is deleted: its spending still counts against the server's cap.
    charity = models.ForeignKey("tenants.Charity", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    feature = models.CharField(max_length=40)
    model = models.CharField(max_length=80)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=6)
    # True while `cost_usd` is the reservation: the call runs, or it ended without telling its token counts.
    cost_estimated = models.BooleanField(default=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RUNNING)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"], name="vision_usage_at"),
            models.Index(fields=["charity", "created_at"], name="vision_usage_charity_at"),
        ]


class VisionBudgetLock(models.Model):
    """A single row, locked while a call reserves its cost: two calls at once cannot both pass on the same total."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
