from enum import Enum

from pydantic_settings import BaseSettings


class TaskBackend(str, Enum):
    # Runs every queued task inline, at enqueue time (development and tests).
    immediate = "immediate"
    # Stores tasks in the database; `manage.py db_worker` runs them (production).
    database = "database"


class JobsSettings(BaseSettings):
    """Background work (env prefix JOBS__): the task queue and the periodic-job scheduler.

    `manage.py run_scheduler` runs the jobs listed in `core/settings/jobs.py` on their
    schedule; `manage.py db_worker` runs queued tasks when `task_backend=database`.
    """

    task_backend: TaskBackend = TaskBackend.immediate
    # Wall-clock times in the schedule (daily_at) are in this zone.
    timezone: str = "UTC"
    # The scheduler wakes up at least this often to look for due jobs.
    tick_seconds: int = 15
    # A job run holds its lease at most this long: a scheduler that dies mid-run frees the job after it.
    lease_seconds: int = 3600
    # Comma-separated job names the scheduler must not run (e.g. "surveys_tick,prune_history").
    disabled: str = ""
    # Finished task rows (database backend) are deleted after this many days.
    task_result_retention_days: int = 14

    @property
    def disabled_names(self) -> frozenset[str]:
        return frozenset(name.strip() for name in self.disabled.split(",") if name.strip())
