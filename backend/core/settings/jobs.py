"""Background work: the task backend (`TASKS`) and the periodic jobs (`SCHEDULED_JOBS`).

Add a periodic job with one line: a unique name, the management command (and its arguments), and `every_seconds=` or
`daily_at="HH:MM"` in `JOBS__TIMEZONE` (add `weekdays=("sun",)` for a weekly job). `manage.py run_scheduler` runs them.
Commands must be safe to run twice: after downtime a missed daily job runs once when the scheduler is back.
"""

from apps.jobs.schedule import ScheduledJob
from config import settings
from config.jobs import TaskBackend

__all__ = ["SCHEDULED_JOBS", "TASKS"]

_jobs = settings.jobs

_TASK_BACKENDS = {
    TaskBackend.immediate: "django.tasks.backends.immediate.ImmediateBackend",
    TaskBackend.database: "django_tasks_db.DatabaseBackend",
}

TASKS = {"default": {"BACKEND": _TASK_BACKENDS[_jobs.task_backend], "QUEUES": ["default"]}}

SCHEDULED_JOBS = [
    ScheduledJob("send_pending_emails", "send_pending_emails", every_seconds=60, lease_seconds=10 * 60),
    # A mail's body, context and attachments go a week after it was sent or given up.
    ScheduledJob("prune_outbound_emails", "prune_outbound_emails", daily_at="04:48"),
    # Counts only, for the people who chose a daily e-mail.
    ScheduledJob("send_notification_digests", "send_notification_digests", daily_at="08:10"),
    ScheduledJob("notify_expiring_files", "notify_expiring_files", daily_at="08:00"),
    # One reminder per task and due date.
    ScheduledJob("notify_due_tasks", "notify_due_tasks", daily_at="07:30"),
    ScheduledJob("prune_history", "prune_history", daily_at="04:00", weekdays=("sun",)),
    ScheduledJob("prune_refresh_families", "prune_refresh_families", daily_at="04:10"),
    ScheduledJob("purge_applications", "purge_applications", daily_at="04:30", weekdays=("sun",)),
    # Survey responses past their retention, and photos that no response used.
    ScheduledJob("surveys_tick", "surveys_tick", daily_at="04:35"),
    ScheduledJob("autonotify_tick", "autonotify_tick", every_seconds=300, lease_seconds=10 * 60),
    ScheduledJob("prune_autonotify_sends", "prune_autonotify_sends", daily_at="04:52"),
    # Waiting photo drafts are read one at a time; the monthly cap and the person's rights are checked again.
    ScheduledJob("photo_import_tick", "photo_import_tick", every_seconds=60, lease_seconds=20 * 60),
    # Drafts nobody approved are deleted after their retention, with a record that they were deleted.
    ScheduledJob("photo_import_retention", "photo_import_tick", args=("--retention",), daily_at="04:41"),
]

if _jobs.task_backend == TaskBackend.database:
    SCHEDULED_JOBS.append(
        ScheduledJob(
            "prune_task_results",
            "prune_db_task_results",
            args=("--queue-name", "default", "--min-age-days", str(_jobs.task_result_retention_days)),
            daily_at="04:15",
        )
    )
