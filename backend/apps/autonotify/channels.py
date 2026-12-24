"""How a decided send leaves.

- **E-mail**: rendered now with the `autonotify` mail template and queued with `apps.mailer.services.queue_email`
  (delivered after commit, retried by the mailer); the send row points at the `OutboundEmail`.
- **Bell**: a `tasks.Notification` for a staff member, written at once in the same transaction.
"""

from apps.autonotify import compose as composing
from apps.autonotify import optouts, org_settings
from apps.autonotify.contracts import BELL, TRANSACTIONAL
from apps.autonotify.models import AutoNotifySend

# Every automatic mail says so (RFC 3834): out-of-office replies and auto-forwarders leave it alone.
AUTOMATIC_HEADERS = {"Auto-Submitted": "auto-generated"}


def queue_email(target, row: AutoNotifySend, composition, settings, address: str) -> None:
    from apps.mailer.services import queue_email as mailer_queue

    charity, effective = target.charity, target.effective
    headers = dict(AUTOMATIC_HEADERS)
    unsubscribe_url = ""
    if effective.spec.category != TRANSACTIONAL:
        token = optouts.make_token(charity, address)
        unsubscribe_url = optouts.unsubscribe_url(token)
        headers.update(optouts.list_headers(token))
    context = composing.email_context(
        charity, effective, composition, unsubscribe_url=unsubscribe_url, replyable=bool(settings.reply_to)
    )
    row.email = mailer_queue(
        address,
        composing.TEMPLATE_KEY,
        context,
        locale=composition.locale,
        charity=charity,
        attachments=composition.attachments,
        reply_to=settings.reply_to,
        from_name=org_settings.sender_name(charity, settings),
        headers=headers,
    )
    row.save(update_fields=["email"])


def ring_bell(target, row: AutoNotifySend, composition, user_id: str) -> None:
    from apps.tasks.models import Notification

    primary = next((button for button in composition.buttons if button.primary), None)
    Notification.objects.create(
        charity=target.charity,
        recipient_id=user_id,
        type=Notification.Type.AUTOMATIC,
        payload={
            "rule": target.effective.key,
            "title": composition.subject,
            "body": composition.body,
            "url": primary.url if primary else "",
        },
    )
    row.status = AutoNotifySend.Status.SENT
    row.save(update_fields=["status", "updated_at"])


def dispatch(target, row: AutoNotifySend, composition, settings, address: str) -> None:
    if row.channel == BELL:
        ring_bell(target, row, composition, address)
    else:
        queue_email(target, row, composition, settings, address)
