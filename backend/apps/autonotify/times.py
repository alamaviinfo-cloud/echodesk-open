"""Time in the organization's own zone (`Charity.timezone`): local dates for anchors, quiet hours, the cap's day.

Every datetime the engine stores or compares is aware. Around a daylight-saving change Python's `fold=0` decides:
a wall-clock time skipped in spring lands just after the gap.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apps.tenants.organization import DEFAULT_TIMEZONE


def zone_of(charity) -> ZoneInfo:
    try:
        return ZoneInfo(getattr(charity, "timezone", "") or DEFAULT_TIMEZONE)
    except ZoneInfoNotFoundError, ValueError:
        return ZoneInfo(DEFAULT_TIMEZONE)


def at_local(charity, day: date, at: time | None = None) -> datetime:
    """`day` at the wall-clock time `at` (midnight when None) in the organization's zone — for anchors built from a
    date and an optional time (a visit day)."""
    return datetime.combine(day, at or time(0, 0)).replace(tzinfo=zone_of(charity))


def local(charity, moment: datetime) -> datetime:
    return moment.astimezone(zone_of(charity))


def day_bounds(charity, moment: datetime) -> tuple[datetime, datetime]:
    """The organization's local day around `moment`: [start, next start)."""
    today = local(charity, moment).date()
    return at_local(charity, today), at_local(charity, today + timedelta(days=1))


def quiet_until(charity, moment: datetime, start: time, end: time) -> datetime | None:
    """When the quiet window around `moment` ends, or None when `moment` is outside it (start == end: no window).

    A window may cross midnight (21:00 → 09:00)."""
    if start == end:
        return None
    here = local(charity, moment)
    clock, today = here.time().replace(tzinfo=None), here.date()
    if start < end:
        inside = start <= clock < end
        ends_on = today
    else:
        inside = clock >= start or clock < end
        ends_on = today + timedelta(days=1) if clock >= start else today
    return at_local(charity, ends_on, end) if inside else None
