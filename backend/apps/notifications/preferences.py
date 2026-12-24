"""Read and write one person's notification preferences."""

from django.db import transaction

from apps.notifications.groups import GROUPS
from apps.notifications.models import NotificationPreference


class UnknownGroup(ValueError):
    pass


def for_person(charity_id, user_id) -> list[dict]:
    """Every group in display order; off where the person has no row."""
    chosen = dict(
        NotificationPreference.objects.filter(charity_id=charity_id, user_id=user_id).values_list("group", "email")
    )
    return [{"group": group, "email": chosen.get(group, False), "locked_in_app": True} for group in GROUPS]


def save(charity_id, user_id, choices: dict[str, bool]) -> list[dict]:
    """Write only the person's own rows; a row is created the first time a group is changed."""
    if unknown := sorted(set(choices) - set(GROUPS)):
        raise UnknownGroup(unknown[0])
    with transaction.atomic():
        for group, email in choices.items():
            NotificationPreference.objects.update_or_create(
                charity_id=charity_id, user_id=user_id, group=group, defaults={"email": email}
            )
    return for_person(charity_id, user_id)
