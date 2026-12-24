from datetime import datetime

from pydantic import BaseModel


class ScheduledJobOut(BaseModel):
    name: str
    command: str
    args: list[str]
    # "every 30min", "daily 03:00", "sun 04:00"
    schedule: str
    every_seconds: int | None
    daily_at: str | None
    weekdays: list[str]
    enabled: bool
    command_installed: bool
    # never | running | succeeded | failed | missing
    status: str
    # A run holds the job's lease right now.
    running: bool
    next_due_at: datetime | None
    last_started_at: datetime | None
    last_finished_at: datetime | None
    last_success_at: datetime | None
    last_failure_at: datetime | None
    last_duration_ms: int | None
    last_output: str
    last_error: str
    run_count: int
    failure_count: int
    consecutive_failures: int


class TaskQueueOut(BaseModel):
    # immediate (inline, development) | database (db_worker)
    backend: str
    # Database backend only; null with the immediate backend.
    ready: int | None = None
    running: int | None = None
    failed_last_24h: int | None = None


class JobsOverviewOut(BaseModel):
    timezone: str
    jobs: list[ScheduledJobOut]
    queue: TaskQueueOut
