"""File numbers.

A number is handed out while the organization's `OrphanSettings` row is locked (`select_for_update`), so two files
created at the same moment never get the same one. It comes from a counter that only goes up: a deleted file's number
is never handed out again.
"""

import re

from django.db import IntegrityError, transaction

from .models import OrphanSettings

FILE_PREFIX = re.compile(r"^[A-Z]{1,6}$")


def settings_for(charity) -> OrphanSettings:
    """The organization's settings row (made with the defaults the first time)."""
    row = OrphanSettings.objects.filter(charity=charity).first()
    if row is not None:
        return row
    try:
        with transaction.atomic():
            return OrphanSettings.objects.create(charity=charity)
    except IntegrityError:  # made by a concurrent request meanwhile
        return OrphanSettings.objects.get(charity=charity)


def locked_settings(charity) -> OrphanSettings:
    """The settings row under a row lock; call inside `transaction.atomic()`."""
    settings_for(charity)
    return OrphanSettings.objects.select_for_update().get(charity=charity)


def next_file_number(settings: OrphanSettings) -> str:
    """Take the next number from the locked settings row."""
    number = settings.next_file_number
    settings.next_file_number = number + 1
    settings.save(update_fields=["next_file_number"])
    return f"{settings.file_prefix}-{number:06d}"
