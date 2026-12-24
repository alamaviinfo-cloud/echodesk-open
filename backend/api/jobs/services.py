"""Read-only status of the scheduled jobs and the task queue for the platform admin."""

from datetime import timedelta

from django.db.models import Count, Q
from django.tasks import TaskResultStatus, task_backends
from django.tasks.backends.immediate import ImmediateBackend
from django.utils import timezone
from django_tasks_db.backend import DatabaseBackend
from django_tasks_db.models import DBTaskResult

from apps.jobs import runner
from apps.jobs.models import ScheduledJobState
from apps.jobs.schedule import ScheduledJob
from config import settings


def jobs_overview_sync() -> dict:
    jobs = runner.registered_jobs()
    states = {state.name: state for state in ScheduledJobState.objects.filter(name__in=[j.name for j in jobs])}
    now = timezone.now()
    return {
        "timezone": settings.jobs.timezone,
        "jobs": [_job_row(job, states.get(job.name), now) for job in jobs],
        "queue": _queue_stats(now),
    }


def _job_row(job: ScheduledJob, state: ScheduledJobState | None, now) -> dict:
    state = state or ScheduledJobState(name=job.name)
    enabled = job.name not in settings.jobs.disabled_names
    installed = runner.command_installed(job.command)
    return {
        "name": job.name,
        "command": job.command,
        "args": list(job.args),
        "schedule": job.schedule_text,
        "every_seconds": job.every_seconds,
        "daily_at": job.daily_at,
        "weekdays": list(job.weekdays),
        "enabled": enabled,
        "command_installed": installed,
        "status": state.last_status,
        "running": bool(state.lease_expires_at and state.lease_expires_at > now),
        "next_due_at": (
            job.next_due_at(state.last_started_at, now, runner.schedule_zone()) if enabled and installed else None
        ),
        "last_started_at": state.last_started_at,
        "last_finished_at": state.last_finished_at,
        "last_success_at": state.last_success_at,
        "last_failure_at": state.last_failure_at,
        "last_duration_ms": state.last_duration_ms,
        "last_output": state.last_output,
        "last_error": state.last_error,
        "run_count": state.run_count,
        "failure_count": state.failure_count,
        "consecutive_failures": state.consecutive_failures,
    }


def _queue_stats(now) -> dict:
    backend = task_backends["default"]
    if not isinstance(backend, DatabaseBackend):
        return {"backend": "immediate" if isinstance(backend, ImmediateBackend) else type(backend).__name__}

    counts = DBTaskResult.objects.aggregate(
        ready=Count("id", filter=Q(status=TaskResultStatus.READY)),
        running=Count("id", filter=Q(status=TaskResultStatus.RUNNING)),
        failed_last_24h=Count(
            "id", filter=Q(status=TaskResultStatus.FAILED, finished_at__gte=now - timedelta(hours=24))
        ),
    )
    return {"backend": "database", **counts}
