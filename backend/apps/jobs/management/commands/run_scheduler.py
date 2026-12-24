"""Run the periodic jobs of `settings.SCHEDULED_JOBS` (core/settings/jobs.py) in place of cron.

    uv run python manage.py run_scheduler            # long-running loop (the `scheduler` service)
    uv run python manage.py run_scheduler --once     # one pass: every due job once, then exit
    uv run python manage.py run_scheduler --job prune_history  # run that job now, due or not
    uv run python manage.py run_scheduler --list     # the schedule and each job's last run

Several replicas may run side by side: each job run takes the job's lease row first.
SIGTERM/SIGINT stop the loop after the job that is running.
"""

import logging
import signal
import threading

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from apps.jobs import runner
from config import settings

logger = logging.getLogger("apps.jobs.scheduler")


class Command(BaseCommand):
    help = "Run the periodic jobs in settings.SCHEDULED_JOBS (long-running unless --once/--job/--list)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run every due job once, then exit.")
        parser.add_argument(
            "--job",
            action="append",
            default=[],
            dest="jobs",
            metavar="NAME",
            help="Run this job now, due or not (repeatable).",
        )
        parser.add_argument("--list", action="store_true", dest="show_list", help="Print the schedule and exit.")

    def handle(self, *args, once: bool, jobs: list[str], show_list: bool, **options):
        if show_list:
            self._print_schedule()
            return
        holder = runner.new_holder()
        if jobs:
            self._report(runner.run_due_jobs(holder, forced=self._known_names(jobs)))
            return
        if once:
            self._report(runner.run_due_jobs(holder))
            return
        self._loop(holder)

    def _loop(self, holder: str) -> None:
        tick = runner.tick_seconds()
        stop = threading.Event()

        def _request_stop(signum, _frame):
            logger.info("scheduler received %s, stopping after the current job", signal.Signals(signum).name)
            stop.set()

        signal.signal(signal.SIGTERM, _request_stop)
        signal.signal(signal.SIGINT, _request_stop)
        names = ", ".join(job.name for job in runner.registered_jobs())
        logger.info("scheduler %s started (%s): %s", holder, settings.jobs.timezone, names)
        while not stop.is_set():
            # A long-lived process must drop connections the database closed meanwhile, as Django does per request.
            close_old_connections()
            try:
                for outcome in runner.run_due_jobs(holder, should_stop=stop.is_set):
                    if outcome.result in ("succeeded", "failed"):
                        self.stdout.write(self._describe(outcome))
                wait = runner.seconds_until_next_due()
            except Exception:  # the database is unreachable, say: try again next tick
                logger.exception("scheduler pass failed")
                wait = tick
            close_old_connections()
            stop.wait(min(max(wait, 1.0), tick))
        logger.info("scheduler %s stopped", holder)

    def _known_names(self, names: list[str]) -> frozenset[str]:
        known = {job.name for job in runner.registered_jobs()}
        unknown = sorted(set(names) - known)
        if unknown:
            raise CommandError(f"Unknown job(s): {', '.join(unknown)}. Known: {', '.join(sorted(known))}")
        return frozenset(names)

    def _report(self, outcomes) -> None:
        for outcome in outcomes:
            self.stdout.write(self._describe(outcome))

    @staticmethod
    def _describe(outcome: runner.RunOutcome) -> str:
        line = f"{outcome.name}: {outcome.result}"
        if outcome.duration_ms is not None:
            line += f" in {outcome.duration_ms} ms"
        if outcome.error:
            line += f" ({outcome.error})"
        return line

    def _print_schedule(self) -> None:
        jobs = runner.registered_jobs()
        states = runner.load_states(jobs)
        now, zone = timezone.now(), runner.schedule_zone()
        for job in jobs:
            state = states[job.name]
            if job.name in settings.jobs.disabled_names:
                upcoming = "disabled"
            elif not runner.command_installed(job.command):
                upcoming = "command not installed"
            else:
                upcoming = f"next {job.next_due_at(state.last_started_at, now, zone).astimezone(zone):%Y-%m-%d %H:%M}"
            last = state.last_started_at.astimezone(zone).strftime("%Y-%m-%d %H:%M") if state.last_started_at else "-"
            self.stdout.write(f"{job.name:<28} {job.schedule_text:<18} last {last} ({state.last_status}), {upcoming}")
