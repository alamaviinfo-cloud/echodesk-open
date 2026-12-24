from django.db import models


class ScheduledJobState(models.Model):
    """One row per scheduled job: its run lease and the outcome of its latest runs.

    Operational data of the installation (no charity): which job ran when, how long it
    took and why it last failed. The lease is taken with a single conditional
    UPDATE, so it works the same on SQLite and Postgres.
    """

    class Status(models.TextChoices):
        NEVER = "never", "Never ran"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        # The command backing the job is not installed (yet) — nothing ran.
        MISSING = "missing", "Command not installed"

    name = models.CharField(max_length=100, unique=True)
    lease_holder = models.CharField(max_length=120, blank=True, default="")
    lease_expires_at = models.DateTimeField(null=True, blank=True)
    last_status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEVER)
    last_started_at = models.DateTimeField(null=True, blank=True)
    last_finished_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_failure_at = models.DateTimeField(null=True, blank=True)
    last_duration_ms = models.PositiveIntegerField(null=True, blank=True)
    # The tail of the command's output and of the last error's traceback, kept short.
    last_output = models.TextField(blank=True, default="")
    last_error = models.TextField(blank=True, default="")
    run_count = models.PositiveIntegerField(default=0)
    failure_count = models.PositiveIntegerField(default=0)
    consecutive_failures = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.last_status})"
