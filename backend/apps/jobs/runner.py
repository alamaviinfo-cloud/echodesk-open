"""Running scheduled jobs: decide what is due, take the job's lease, run its command, record the outcome.

The lease is one conditional UPDATE on the job's `ScheduledJobState` row that also
requires `last_started_at` to be what this scheduler saw when it judged the job due.
So of two scheduler replicas only one runs a job per slot — even when the other read
the row before the first started — and a crashed run frees the job once its lease
expires. A failing job is logged (Sentry picks the error log up) and recorded; it
never stops the other jobs or the scheduler loop.
"""

import io
import logging
import os
import socket
import time
import traceback
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings as django_settings
from django.core.management import call_command, get_commands
from django.db.models import F, Q
from django.utils import timezone

from apps.jobs.models import ScheduledJobState
from apps.jobs.schedule import ScheduledJob
from config import settings

logger = logging.getLogger(__name__)

# Kept from the end of a run's output / a failure's traceback.
TEXT_TAIL_CHARS = 4000

Status = ScheduledJobState.Status


@dataclass(frozen=True)
class RunOutcome:
    name: str
    # succeeded | failed | missing (command not installed) | leased (another scheduler has it)
    # | not_due | disabled
    result: str
    duration_ms: int | None = None
    error: str = ""


def registered_jobs() -> list[ScheduledJob]:
    return list(django_settings.SCHEDULED_JOBS)


def tick_seconds() -> float:
    return float(settings.jobs.tick_seconds)


def schedule_zone() -> ZoneInfo:
    return ZoneInfo(settings.jobs.timezone)


def new_holder() -> str:
    return f"scheduler:{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"[:120]


def command_installed(command: str) -> bool:
    return command in get_commands()


def load_states(jobs: list[ScheduledJob]) -> dict[str, ScheduledJobState]:
    """The jobs' state rows, creating the missing ones (another scheduler may create them at the same time)."""
    names = [job.name for job in jobs]
    states = {state.name: state for state in ScheduledJobState.objects.filter(name__in=names)}
    missing = [ScheduledJobState(name=name) for name in names if name not in states]
    if missing:
        ScheduledJobState.objects.bulk_create(missing, ignore_conflicts=True)
        states = {state.name: state for state in ScheduledJobState.objects.filter(name__in=names)}
    return states


def run_due_jobs(holder: str, *, forced: frozenset[str] | None = None, should_stop=None) -> list[RunOutcome]:
    """One scheduler pass: every due job, one after the other — or only the `forced` ones, due or not."""
    jobs = registered_jobs()
    if forced is not None:
        jobs = [job for job in jobs if job.name in forced]
    states = load_states(jobs)
    outcomes = []
    for job in jobs:
        if should_stop is not None and should_stop():
            break
        outcomes.append(run_job_if_due(job, states[job.name], holder, force=forced is not None))
    return outcomes


def run_job_if_due(job: ScheduledJob, state: ScheduledJobState, holder: str, *, force: bool = False) -> RunOutcome:
    if not force and job.name in settings.jobs.disabled_names:
        return RunOutcome(job.name, "disabled")
    now = timezone.now()
    if not force and not job.is_due(state.last_started_at, now, schedule_zone()):
        return RunOutcome(job.name, "not_due")
    if not command_installed(job.command):
        _record_missing(job.name)
        return RunOutcome(job.name, "missing")
    if not acquire_lease(job, holder, seen_started_at=state.last_started_at, now=now, force=force):
        return RunOutcome(job.name, "leased")
    return _run(job, holder)


def acquire_lease(
    job: ScheduledJob, holder: str, *, seen_started_at: datetime | None, now: datetime, force: bool = False
) -> bool:
    lease = timedelta(seconds=job.lease_seconds or settings.jobs.lease_seconds)
    rows = ScheduledJobState.objects.filter(name=job.name).filter(
        Q(lease_expires_at__isnull=True) | Q(lease_expires_at__lte=now)
    )
    if not force:
        # Someone started the job after we read its row: that run was this slot's run.
        if seen_started_at is None:
            rows = rows.filter(last_started_at__isnull=True)
        else:
            rows = rows.filter(last_started_at=seen_started_at)
    taken = rows.update(
        lease_holder=holder, lease_expires_at=now + lease, last_started_at=now, last_status=Status.RUNNING
    )
    return taken == 1


def _run(job: ScheduledJob, holder: str) -> RunOutcome:
    output = io.StringIO()
    started = time.monotonic()
    logger.info("scheduled job %s started", job.name)
    try:
        call_command(job.command, *job.args, stdout=output, stderr=output)
    except (Exception, SystemExit) as exc:
        duration_ms = _elapsed_ms(started)
        logger.exception("scheduled job %s failed after %d ms", job.name, duration_ms)
        _record_finish(job.name, holder, duration_ms, output.getvalue(), succeeded=False, error=traceback.format_exc())
        return RunOutcome(job.name, "failed", duration_ms, error=f"{type(exc).__name__}: {exc}"[:300])
    duration_ms = _elapsed_ms(started)
    logger.info("scheduled job %s succeeded in %d ms", job.name, duration_ms)
    _record_finish(job.name, holder, duration_ms, output.getvalue(), succeeded=True)
    return RunOutcome(job.name, "succeeded", duration_ms)


def _record_finish(name: str, holder: str, duration_ms: int, output: str, *, succeeded: bool, error: str = "") -> None:
    now = timezone.now()
    fields = {
        "lease_holder": "",
        "lease_expires_at": None,
        "last_finished_at": now,
        "last_duration_ms": duration_ms,
        "last_output": _tail(output),
        "run_count": F("run_count") + 1,
    }
    if succeeded:
        fields |= {"last_status": Status.SUCCEEDED, "last_success_at": now, "consecutive_failures": 0}
    else:
        fields |= {
            "last_status": Status.FAILED,
            "last_failure_at": now,
            "last_error": _tail(error),
            "failure_count": F("failure_count") + 1,
            "consecutive_failures": F("consecutive_failures") + 1,
        }
    if not ScheduledJobState.objects.filter(name=name, lease_holder=holder).update(**fields):
        logger.warning("scheduled job %s finished after its lease was taken over; outcome not recorded", name)


def _record_missing(name: str) -> None:
    ScheduledJobState.objects.filter(name=name).exclude(last_status=Status.MISSING).update(last_status=Status.MISSING)


def seconds_until_next_due(now: datetime | None = None) -> float:
    """How long the scheduler may sleep before some enabled job is due (0 when one already is).

    Jobs whose command is not installed are always "due" but never run: counting them would wake the
    loop every second."""
    now = now or timezone.now()
    jobs = [
        job
        for job in registered_jobs()
        if job.name not in settings.jobs.disabled_names and command_installed(job.command)
    ]
    if not jobs:
        return tick_seconds()
    started = dict(
        ScheduledJobState.objects.filter(name__in=[j.name for j in jobs]).values_list("name", "last_started_at")
    )
    zone = schedule_zone()
    next_due = min(job.next_due_at(started.get(job.name), now, zone) for job in jobs)
    return max(0.0, (next_due - now).total_seconds())


def _elapsed_ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def _tail(text: str) -> str:
    text = text.strip()
    return text if len(text) <= TEXT_TAIL_CHARS else "…" + text[-TEXT_TAIL_CHARS:]
