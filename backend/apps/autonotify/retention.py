"""How long the send log is kept: `RETENTION_DAYS` after a row was last touched.

The log holds ids, statuses and times only; past this a record is long out of every rule's window, so dropping
its rows cannot make anything go out twice. Rows still waiting (deferred) are never pruned."""

from datetime import timedelta

from django.utils import timezone

from apps.autonotify.models import AutoNotifySend

RETENTION_DAYS = 400


def prune(now=None) -> int:
    cutoff = (now or timezone.now()) - timedelta(days=RETENTION_DAYS)
    deleted, _ = (
        AutoNotifySend.objects.filter(updated_at__lt=cutoff).exclude(status=AutoNotifySend.Status.DEFERRED).delete()
    )
    return deleted
