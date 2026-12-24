"""The daily e-mail digest: how many unread bells wait in the groups a person chose, never what they say.

Only active members of an active organization get one, and only for bells they may still see
(`api.tasks.access.TaskViewer.bells`). Nothing new means no e-mail.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.mailer.services import frontend_link, queue_email
from apps.notifications.groups import DIGEST_LINES, GROUP_OF, GROUPS
from apps.notifications.models import NotificationPreference
from apps.tasks.models import Notification
from apps.tenants.models import Membership

TEMPLATE = "notification_digest"
# A first digest, or one after a long pause, does not count older bells.
MAX_AGE = timedelta(days=7)


def _counts(charity, user, rows: list[NotificationPreference], now) -> dict[str, int]:
    """{group: unread bells since the group's last digest}."""
    from api.tasks.access import TaskViewer

    counts: dict[str, int] = {}
    for row in rows:
        since = max(row.digest_until or now - MAX_AGE, now - MAX_AGE)
        types = [type_ for type_, group in GROUP_OF.items() if group == row.group]
        bells = Notification.objects.filter(
            charity=charity, recipient=user, read_at__isnull=True, created_at__gt=since, created_at__lte=now
        ).filter(type__in=types)
        counts[row.group] = TaskViewer(charity, user).bells(bells).aggregate(n=Count("id"))["n"]
    return counts


def send_one(membership: Membership, now) -> bool:
    charity, user = membership.charity, membership.user
    with transaction.atomic():
        # Locked, so two runs at once never send the same digest twice.
        rows = list(
            NotificationPreference.objects.select_for_update().filter(
                charity=charity, user=user, email=True, group__in=GROUPS
            )
        )
        counts = _counts(charity, user, rows, now)
        waiting = [group for group in GROUPS if counts.get(group)]
        if not waiting:
            return False
        locale = "tr" if (user.locale or charity.default_locale) == "tr" else "en"
        context = {
            "charity_name": charity.name,
            "bell_lines": [DIGEST_LINES[locale][group].format(n=counts[group]) for group in waiting],
            "panel_link": frontend_link("/notifications", charity=str(charity.pk)),
            "settings_link": frontend_link("/account", tab="notifications", charity=str(charity.pk)),
        }
        queue_email(user.email, TEMPLATE, context, locale=locale, charity=charity)
        NotificationPreference.objects.filter(pk__in=[row.pk for row in rows]).update(digest_until=now)
    return True


def send_due(now=None) -> int:
    """Queue every digest that has something to count; the number queued."""
    now = now or timezone.now()
    wanted = NotificationPreference.objects.filter(email=True).values_list("charity_id", "user_id").distinct()
    sent = 0
    for charity_id, user_id in list(wanted):
        membership = (
            Membership.objects.filter(
                charity_id=charity_id,
                user_id=user_id,
                status=Membership.Status.ACTIVE,
                user__is_active=True,
                charity__is_active=True,
            )
            .select_related("charity", "user")
            .first()
        )
        if membership is not None:
            sent += send_one(membership, now)
    return sent
