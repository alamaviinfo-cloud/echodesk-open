"""What the system works out from a file: the orphan class, the fiqh class, ages, the planned exit date."""

from datetime import date

from . import choices as c

_GONE = frozenset({c.ParentStatus.MISSING, c.ParentStatus.DETAINED})


def orphan_class(father_status: str, mother_status: str) -> str:
    """The computed class. The father's side decides first: a father's death, then his
    disappearance or detention, then the mother's death, then a father who left."""
    father_dead = father_status == c.ParentStatus.DECEASED
    mother_dead = mother_status == c.ParentStatus.DECEASED
    if father_dead and mother_dead:
        return c.OrphanClass.DOUBLE
    if father_dead:
        return c.OrphanClass.PATERNAL
    if father_status in _GONE and mother_status in _GONE:
        return c.OrphanClass.BOTH_MISSING
    if father_status in _GONE:
        return c.OrphanClass.FATHER_MISSING
    if mother_dead:
        return c.OrphanClass.MATERNAL
    if father_status == c.ParentStatus.ABANDONED:
        return c.OrphanClass.ABANDONED
    return c.OrphanClass.NONE


_ANY = frozenset(c.ParentStatus.values)
_DEAD = frozenset({c.ParentStatus.DECEASED})
# Each programme group by the facts that put a child in it:
# (father's statuses, mother's statuses). A child can be in several (mother deceased and father missing: `maternal` and
# `father_missing`). `orphan_class` above picks one label; the groups keep the facts apart, so an organization that
# takes in only some groups (or changes them after the religious authority's opinion) never loses a child to the label.
GROUPS: dict[str, tuple[frozenset, frozenset]] = {
    c.OrphanClass.PATERNAL: (_DEAD, _ANY),
    c.OrphanClass.MATERNAL: (_ANY - _DEAD, _DEAD),  # only the mother has died
    c.OrphanClass.DOUBLE: (_DEAD, _DEAD),
    c.OrphanClass.FATHER_MISSING: (_GONE, _ANY),
    c.OrphanClass.BOTH_MISSING: (_GONE, _GONE),
    c.OrphanClass.ABANDONED: (frozenset({c.ParentStatus.ABANDONED}), _ANY),  # the father is alive but has left
}


def matching_classes(father_status: str, mother_status: str) -> tuple[str, ...]:
    """Every programme group the child is in, in the table's order."""
    return tuple(
        str(group)
        for group, (fathers, mothers) in GROUPS.items()
        if father_status in fathers and (mothers is _ANY or mother_status in mothers)
    )


def group_q(group: str):
    """The files in one programme group, as a filter (the same table as `matching_classes`)."""
    from django.db.models import Q

    fathers, mothers = GROUPS[group]
    q = Q(father_status__in=sorted(fathers))
    return q if mothers is _ANY else q & Q(mother_status__in=sorted(mothers))


def accepted_classes(settings) -> tuple[str, ...]:
    """The organization's accepted classes; none chosen yet = all six."""
    chosen = [value for value in (settings.accepted_classes or []) if value in c.ALL_CLASSES]
    return tuple(chosen) if chosen else c.ALL_CLASSES


def class_accepted(father_status: str, mother_status: str, settings) -> bool:
    """Accepted when any group the child is in is one the organization takes in."""
    accepted = accepted_classes(settings)
    return any(group in accepted for group in matching_classes(father_status, mother_status))


def age_on(birth: date | None, day: date) -> int | None:
    if birth is None:
        return None
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def birthday(birth: date, years: int) -> date:
    try:
        return birth.replace(year=birth.year + years)
    except ValueError:  # 29 February in a year without one
        return birth.replace(year=birth.year + years, day=28)


def planned_exit_date(birth: date | None, settings) -> date | None:
    """The day the child reaches the exit age, moved to the end of that school year."""
    if birth is None:
        return None
    reached = birthday(birth, settings.exit_age)
    if not settings.exit_at_school_year_end:
        return reached
    month, day = settings.school_year_end_month, settings.school_year_end_day
    end = _safe_date(reached.year, month, day)
    return end if end >= reached else _safe_date(reached.year + 1, month, day)


def _safe_date(year: int, month: int, day: int) -> date:
    while day > 28:
        try:
            return date(year, month, day)
        except ValueError:
            day -= 1
    return date(year, month, day)


def fiqh_orphan(father_status: str, birth: date | None, settings, today: date) -> bool | None:
    """Father deceased and below the organization's fiqh age limit; None when no limit is set or the age is unknown.
    Shown with the organization's note ("this is not a religious ruling")."""
    if settings.fiqh_age_limit is None:
        return None
    age = age_on(birth, today)
    if age is None:
        return None
    return father_status == c.ParentStatus.DECEASED and age < settings.fiqh_age_limit


def months_since(day: date | None, today: date) -> int | None:
    if day is None or day > today:
        return None
    return (today.year - day.year) * 12 + today.month - day.month - (today.day < day.day)


def add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    return _safe_date(day.year + month_index // 12, month_index % 12 + 1, min(day.day, 31))


def assent_band(birth: date | None, day: date) -> str:
    age = age_on(birth, day)
    if age is None:
        return ""
    for key, low, high in c.ASSENT_BANDS:
        if low <= age <= high:
            return key
    return ""
