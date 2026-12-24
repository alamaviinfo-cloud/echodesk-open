"""Proof of deletion. The rows hold counts only and are not tracked in the change history, which would be a second log of
the same event."""

from django.db import models
from django.db.models import Q


class DestructionRecord(models.Model):
    """One aggregated row per organization, day and trigger (`apps.destruction.records.record_destruction`).

    A row says how many records of each kind were deleted, by which method and by what, never what they held or whose
    they were. It outlives the organization (`charity_ref` becomes empty), because the proof is needed after the data
    is gone.
    """

    class Trigger(models.TextChoices):
        PURGE = "purge", "Retention purge"
        USER_DELETE = "user_delete", "Deleted by a user"
        ORPHAN = "orphan", "Owning record deleted"

    id = models.BigAutoField(primary_key=True)
    charity_ref = models.ForeignKey(
        "tenants.Charity", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    day = models.DateField()
    trigger = models.CharField(max_length=16, choices=Trigger.choices)
    # What was destroyed, as counts per store: {"survey_responses": 12, "photo_import_pages": 3}.
    counts = models.JSONField(default=dict)
    # Comma-separated when the day's deletions used more than one.
    method = models.CharField(max_length=80, blank=True, default="")
    # A job or module name; never a person's name.
    run_by = models.CharField(max_length=80, blank=True, default="")
    started_at = models.DateTimeField()
    completed_at = models.DateTimeField()

    class Meta:
        ordering = ["-day", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["charity_ref", "day", "trigger"],
                condition=Q(charity_ref__isnull=False),
                name="destruction_one_per_day",
            )
        ]

    def __str__(self):
        return f"{self.trigger} {self.day} ({self.charity_ref_id})"
