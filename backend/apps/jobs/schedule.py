"""What a periodic job is and when it is due: plain Python, imported by `core/settings/jobs.py`.

Nothing here touches the ORM, so the settings module can build the registry before
Django has loaded its apps.
"""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

WEEKDAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


@dataclass(frozen=True)
class ScheduledJob:
    """One periodic job: a management command run on an interval or at a local wall-clock time.

    `ScheduledJob("prune_history", "prune_history", every_seconds=3600)` or
    `ScheduledJob("notify_due_tasks", "notify_due_tasks", daily_at="07:30")`; add `weekdays=("sun",)` to
    a `daily_at` job to make it weekly. A command that is not installed is skipped at run time,
    so a job can be registered before the command that backs it exists.
    """

    name: str
    command: str
    args: tuple[str, ...] = ()
    every_seconds: int | None = None
    # "HH:MM" in JOBS__TIMEZONE (UTC by default).
    daily_at: str | None = None
    weekdays: tuple[str, ...] = ()
    # How long one run may hold the job before another scheduler may take it over (default JOBS__LEASE_SECONDS).
    lease_seconds: int | None = None
    description: str = field(default="", compare=False)

    def __post_init__(self):
        if (self.every_seconds is None) == (self.daily_at is None):
            raise ValueError(f"{self.name}: give exactly one of every_seconds / daily_at")
        if self.every_seconds is not None and self.every_seconds < 1:
            raise ValueError(f"{self.name}: every_seconds must be positive")
        if self.daily_at is not None:
            _parse_clock(self.daily_at)
        if self.weekdays and self.daily_at is None:
            raise ValueError(f"{self.name}: weekdays only go with daily_at")
        unknown = set(self.weekdays) - set(WEEKDAY_NAMES)
        if unknown:
            raise ValueError(f"{self.name}: unknown weekdays {sorted(unknown)}")

    @property
    def schedule_text(self) -> str:
        if self.every_seconds is not None:
            return _interval_text(self.every_seconds)
        days = ",".join(self.weekdays) if self.weekdays else "daily"
        return f"{days} {self.daily_at}"

    def latest_slot(self, now: datetime, zone: ZoneInfo) -> datetime | None:
        """The most recent wall-clock slot at or before `now` (daily_at jobs only)."""
        if self.daily_at is None:
            return None
        local_now = now.astimezone(zone)
        clock = _parse_clock(self.daily_at)
        for days_back in range(8):
            day = local_now.date() - timedelta(days=days_back)
            if self.weekdays and WEEKDAY_NAMES[day.weekday()] not in self.weekdays:
                continue
            slot = datetime.combine(day, clock, tzinfo=zone)
            if slot <= local_now:
                return slot
        return None

    def first_slot_after(self, moment: datetime, zone: ZoneInfo) -> datetime | None:
        """The first wall-clock slot after `moment` (daily_at jobs only): when a clock job that last started then
        became due again — a job that has missed days has been due since the first of them."""
        if self.daily_at is None:
            return None
        local = moment.astimezone(zone)
        clock = _parse_clock(self.daily_at)
        for days_ahead in range(8):
            day = local.date() + timedelta(days=days_ahead)
            if self.weekdays and WEEKDAY_NAMES[day.weekday()] not in self.weekdays:
                continue
            slot = datetime.combine(day, clock, tzinfo=zone)
            if slot > local:
                return slot
        return None

    def is_due(self, last_started_at: datetime | None, now: datetime, zone: ZoneInfo) -> bool:
        """Interval jobs: the interval has passed since the last start. Clock jobs: not yet started since the
        latest slot — a scheduler that was down at 03:00 runs the job once when it is back, not once per
        missed day."""
        if self.every_seconds is not None:
            return last_started_at is None or now - last_started_at >= timedelta(seconds=self.every_seconds)
        slot = self.latest_slot(now, zone)
        if slot is None:
            return False
        return last_started_at is None or last_started_at < slot

    def next_due_at(self, last_started_at: datetime | None, now: datetime, zone: ZoneInfo) -> datetime:
        """When the job is next due (now, when it already is)."""
        if self.is_due(last_started_at, now, zone):
            return now
        if self.every_seconds is not None:
            return last_started_at + timedelta(seconds=self.every_seconds)
        local_now = now.astimezone(zone)
        clock = _parse_clock(self.daily_at)
        for days_ahead in range(8):
            day = local_now.date() + timedelta(days=days_ahead)
            if self.weekdays and WEEKDAY_NAMES[day.weekday()] not in self.weekdays:
                continue
            slot = datetime.combine(day, clock, tzinfo=zone)
            if slot > local_now:
                return slot
        return now + timedelta(days=7)


def _parse_clock(value: str) -> time:
    try:
        hours, minutes = value.split(":")
        return time(int(hours), int(minutes))
    except ValueError as exc:
        raise ValueError(f"daily_at must be HH:MM, got {value!r}") from exc


def _interval_text(seconds: int) -> str:
    for unit, size in (("d", 86400), ("h", 3600), ("min", 60)):
        if seconds % size == 0:
            return f"every {seconds // size}{unit}"
    return f"every {seconds}s"
