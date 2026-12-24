"""One person's notification preferences per organization and type group.

A row exists only after the person changes a group; no row means no e-mail digest for it. The bell and the in-app list
are never switched off.
"""

import uuid

from django.conf import settings
from django.db import models


class NotificationPreference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    group = models.CharField(max_length=32)
    email = models.BooleanField(default=False)
    # What the last digest covered: the next one counts from here, so running the job again repeats nothing.
    digest_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["charity", "user", "group"], name="notification_pref_unique_group"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} · {self.group}"
