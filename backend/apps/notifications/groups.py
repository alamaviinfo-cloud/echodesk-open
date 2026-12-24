"""Bell type → preference group. Must match the frontend's `utils/notificationGroups.ts`.

Every `tasks.Notification.Type` is in exactly one group; `check_groups` refuses to start otherwise.
"""

from django.core.exceptions import ImproperlyConfigured

# In display order.
_MEMBERS: dict[str, tuple[str, ...]] = {
    "work": ("task_assigned", "task_commented", "task_completed", "task_due", "automatic"),
    "requests": ("volunteer_application", "beneficiary_application"),
    "legal": ("file_expiring",),
}
GROUPS: tuple[str, ...] = tuple(_MEMBERS)
GROUP_OF: dict[str, str] = {type_: group for group, types in _MEMBERS.items() for type_ in types}

# The digest's content-free count lines, per e-mail locale.
DIGEST_LINES: dict[str, dict[str, str]] = {
    "tr": {
        "work": "Görevlerde {n} okunmamış bildirim",
        "requests": "Başvurularda {n} okunmamış bildirim",
        "legal": "Belge sürelerinde {n} okunmamış bildirim",
    },
    "en": {
        "work": "{n} unread in tasks",
        "requests": "{n} unread in applications",
        "legal": "{n} unread about document dates",
    },
}


def check_groups() -> None:
    from apps.tasks.models import Notification

    missing = sorted(set(Notification.Type.values) - set(GROUP_OF))
    if missing:
        raise ImproperlyConfigured(f"notifications: no preference group for {', '.join(missing)}")
