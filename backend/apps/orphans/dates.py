"""Days as the organization's own calendar counts them."""

from datetime import date, datetime

from django.utils import timezone

from apps.autonotify.times import local


def day_of(charity, moment: datetime) -> date:
    return local(charity, moment).date()


def charity_today(charity) -> date:
    return day_of(charity, timezone.now())
