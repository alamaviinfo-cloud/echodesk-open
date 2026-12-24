"""How long a mail's content stays in the outbox: `CONTENT_DAYS` after it was sent or given up.

`prune_outbound_emails` (daily) blanks the body, the stored context, the attachments and the extra headers of
mails sent or finally failed more than `CONTENT_DAYS` ago. The row itself stays as the delivery log (status,
template, subject, times, organization, recipient). Idempotent: a mail already blanked is not touched again.
"""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.mailer.models import OutboundEmail

CONTENT_DAYS = 7
BATCH = 1000

_BLANK = {"body_text": "", "body_html": "", "context": {}, "attachments": [], "headers": {}}


def _finished_before(cutoff) -> Q:
    sent = Q(status=OutboundEmail.Status.SENT, sent_at__lt=cutoff)
    # A failure the mailer gave up on has no next attempt; its last try was within hours of being queued.
    given_up = Q(status=OutboundEmail.Status.FAILED, next_attempt_at__isnull=True, created_at__lt=cutoff)
    return sent | given_up


def prune(now=None) -> int:
    """Blank the content of finished mails older than `CONTENT_DAYS`; the number of mails blanked."""
    cutoff = (now or timezone.now()) - timedelta(days=CONTENT_DAYS)
    due = OutboundEmail.objects.filter(_finished_before(cutoff)).exclude(**_BLANK)
    blanked = 0
    while ids := list(due.order_by("id").values_list("id", flat=True)[:BATCH]):
        blanked += OutboundEmail.objects.filter(id__in=ids).update(**_BLANK)
    return blanked
