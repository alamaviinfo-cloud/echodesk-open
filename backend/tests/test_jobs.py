"""Background work: when a periodic job is due, that it runs once however many schedulers there are, and the queue."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.core.management import call_command, get_commands
from django.db import transaction
from django.utils import timezone

from apps.jobs import queue, runner
from apps.jobs.models import ScheduledJobState
from apps.jobs.schedule import ScheduledJob

pytestmark = pytest.mark.django_db(transaction=True)

CLOCK = ScheduledJob("nightly", "send_pending_emails", daily_at="03:00")
ISTANBUL = ZoneInfo("Europe/Istanbul")


@pytest.fixture
def jobs(settings, monkeypatch):
    """One job every minute; the list of its runs. `ran.fail = True` makes it raise."""

    class Ran(list):
        fail = False

    ran = Ran()

    def fake_command(name, *args, **options):
        ran.append(name)
        if ran.fail:
            raise RuntimeError("mail server down")

    monkeypatch.setattr(runner, "call_command", fake_command)
    settings.SCHEDULED_JOBS = [ScheduledJob("mails", "send_pending_emails", every_seconds=60)]
    return ran


# ── When ─────────────────────────────────────────────────────────────────────


def test_a_daily_job_follows_the_local_clock_and_catches_up_once():
    now = datetime(2030, 1, 10, 0, 30, tzinfo=UTC)  # 03:30 in Istanbul
    assert CLOCK.is_due(now - timedelta(days=1), now, ISTANBUL)
    assert not CLOCK.is_due(now - timedelta(minutes=10), now, ISTANBUL)
    assert not CLOCK.is_due(now - timedelta(minutes=40), now - timedelta(minutes=31), ISTANBUL)
    # Down for a week: one run, not seven.
    assert CLOCK.is_due(now - timedelta(days=7), now, ISTANBUL)
    assert not CLOCK.is_due(now, now + timedelta(hours=1), ISTANBUL)


def test_a_weekly_job_runs_only_on_its_day():
    job = ScheduledJob("weekly", "prune_history", daily_at="04:00", weekdays=("sun",))
    sunday = datetime(2030, 1, 6, 5, 0, tzinfo=UTC)
    assert job.is_due(sunday - timedelta(days=2), sunday, ZoneInfo("UTC"))
    assert not job.is_due(sunday, sunday + timedelta(days=3), ZoneInfo("UTC"))


@pytest.mark.parametrize(
    "options",
    [{}, {"every_seconds": 5, "daily_at": "03:00"}, {"every_seconds": 0}, {"daily_at": "25:00"}, {"daily_at": "3 am"}],
)
def test_a_wrong_schedule_is_refused_at_start(options):
    with pytest.raises(ValueError):
        ScheduledJob("wrong", "send_pending_emails", **options)


def test_every_registered_job_exists(settings):
    names = [job.name for job in settings.SCHEDULED_JOBS]
    assert len(names) == len(set(names)) >= 12
    assert {job.command for job in settings.SCHEDULED_JOBS} <= set(get_commands())


def test_the_registered_jobs_run_on_an_empty_installation(settings):
    for job in settings.SCHEDULED_JOBS:
        call_command(job.command, *job.args, verbosity=0)


# ── Once ─────────────────────────────────────────────────────────────────────


def test_a_due_job_runs_once_per_slot(jobs):
    assert [outcome.result for outcome in runner.run_due_jobs("one")] == ["succeeded"]
    assert [outcome.result for outcome in runner.run_due_jobs("one")] == ["not_due"]
    with time_machine.travel(timezone.now() + timedelta(seconds=61), tick=False):
        assert [outcome.result for outcome in runner.run_due_jobs("one")] == ["succeeded"]
    assert len(jobs) == 2


def test_two_schedulers_do_not_run_the_same_job(jobs, settings):
    (job,) = settings.SCHEDULED_JOBS
    # Both read the row before either starts.
    seen = [runner.load_states([job])[job.name] for _ in range(2)]
    results = [runner.run_job_if_due(job, state, f"scheduler {i}").result for i, state in enumerate(seen)]
    assert results == ["succeeded", "leased"]
    assert len(jobs) == 1


def test_a_crashed_run_frees_the_job_when_its_lease_ends(jobs):
    now = timezone.now()
    ScheduledJobState.objects.create(
        name="mails",
        lease_holder="crashed",
        last_started_at=now - timedelta(hours=1),
        lease_expires_at=now + timedelta(minutes=5),
    )
    assert [outcome.result for outcome in runner.run_due_jobs("other")] == ["leased"]
    with time_machine.travel(now + timedelta(minutes=6), tick=False):
        assert [outcome.result for outcome in runner.run_due_jobs("other")] == ["succeeded"]


def test_a_failing_job_is_recorded_and_stops_nothing(jobs, settings):
    settings.SCHEDULED_JOBS = [*settings.SCHEDULED_JOBS, ScheduledJob("more", "prune_history", every_seconds=60)]
    jobs.fail = True
    assert [outcome.result for outcome in runner.run_due_jobs("one")] == ["failed", "failed"]
    state = ScheduledJobState.objects.get(name="mails")
    assert (state.last_status, state.consecutive_failures) == ("failed", 1)
    assert "mail server down" in state.last_error
    jobs.fail = False
    runner.run_due_jobs("one", forced=frozenset({"mails"}))
    state.refresh_from_db()
    assert (state.last_status, state.consecutive_failures, state.failure_count) == ("succeeded", 0, 1)


# ── The queue ────────────────────────────────────────────────────────────────


def test_only_our_own_code_can_be_queued():
    for path in ("os.system", "subprocess.run", "django.core.management.call_command"):
        with pytest.raises(ValueError):
            queue.enqueue(path, "x")


def test_work_queued_in_a_transaction_waits_for_its_end(monkeypatch):
    ran = []
    monkeypatch.setattr("apps.modules.gate.invalidate", ran.append)
    with pytest.raises(RuntimeError), transaction.atomic():
        queue.enqueue_on_commit("apps.modules.gate.invalidate", "rolled back")
        raise RuntimeError
    with transaction.atomic():
        queue.enqueue_on_commit("apps.modules.gate.invalidate", "kept")
        assert ran == []
    assert ran == ["kept"]


def test_a_failing_task_never_reaches_the_caller(monkeypatch):
    def broken(_charity_id):
        raise RuntimeError

    monkeypatch.setattr("apps.modules.gate.invalidate", broken)
    queue.enqueue("apps.modules.gate.invalidate", "x")
