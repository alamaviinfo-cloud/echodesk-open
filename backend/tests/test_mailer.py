"""The mailer: a mail goes out once, after the transaction, is tried again when the server fails, and keeps no link."""

from datetime import timedelta
from io import StringIO

import pytest
import time_machine
from django.core.mail import EmailMultiAlternatives
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from apps.mailer import services
from apps.mailer.console import EmailBackend as ConsoleBackend
from apps.mailer.models import OutboundEmail

pytestmark = pytest.mark.django_db(transaction=True)

LINK = "https://app.example.org/auth/reset-password?token=one-time-token"


def _queue(**options) -> OutboundEmail:
    context = {"user_name": "Deniz <b>Example</b>", "reset_url": LINK, "valid_minutes": 60}
    return services.queue_email("person@example.org", "password_reset", context, **options)


@pytest.fixture
def broken_server(monkeypatch):
    """The mail server refuses until `broken_server()` is called."""
    from django.core.mail import EmailMultiAlternatives

    send = EmailMultiAlternatives.send

    def refuse(self, *args, **kwargs):
        raise ConnectionRefusedError("no answer")

    monkeypatch.setattr(EmailMultiAlternatives, "send", refuse)
    return lambda: monkeypatch.setattr(EmailMultiAlternatives, "send", send)


def test_a_mail_goes_out_after_the_transaction(mailoutbox):
    with transaction.atomic():
        _queue()
        assert mailoutbox == []
    (mail,) = mailoutbox
    assert LINK in mail.body
    html = mail.alternatives[0][0]
    assert "&lt;b&gt;Example" in html and "<b>Example" not in html

    with pytest.raises(RuntimeError), transaction.atomic():
        _queue()
        raise RuntimeError
    assert len(mailoutbox) == 1


def test_a_one_time_link_does_not_stay_in_the_outbox(mailoutbox):
    row = _queue()
    row.refresh_from_db()
    assert row.status == OutboundEmail.Status.SENT
    assert "one-time-token" not in f"{row.body_text}{row.body_html}{row.context}"


def test_a_failed_mail_is_tried_again_later_and_given_up_in_the_end(mailoutbox, broken_server):
    row = _queue()
    row.refresh_from_db()
    assert (row.status, row.attempts) == ("failed", 1)
    assert services.deliver_pending()["failed"] == 0  # not yet
    now = timezone.now()
    for attempt in range(2, services.MAX_ATTEMPTS + 1):
        now += timedelta(hours=3)
        with time_machine.travel(now, tick=False):
            assert services.deliver_pending()["failed"] == 1, attempt
    row.refresh_from_db()
    assert (row.attempts, row.next_attempt_at) == (services.MAX_ATTEMPTS, None)
    broken_server()
    with time_machine.travel(now + timedelta(days=1), tick=False):
        assert services.deliver_pending()["sent"] == 0


def test_the_command_delivers_what_failed_before(mailoutbox, broken_server):
    _queue()
    broken_server()
    with time_machine.travel(timezone.now() + timedelta(minutes=2), tick=False):
        call_command("send_pending_emails", verbosity=0)
    assert len(mailoutbox) == 1


def test_two_senders_send_one_mail(mailoutbox):
    row = OutboundEmail.objects.create(
        to_address="person@example.org",
        subject="Hello",
        template_key="x",
        body_text="Hi",
        next_attempt_at=timezone.now(),
    )
    assert services._claim(row.pk) is not None
    assert services.deliver_one(row.pk) == "skipped"
    assert mailoutbox == []


@pytest.mark.parametrize(
    "name", ['Aid" <evil@example.org>', "=?utf-8?q?x=40example=2Eorg?=", "Aid\r\nBcc: x@example.org"]
)
def test_a_sender_name_never_adds_an_address_or_a_header(mailoutbox, name):
    _queue(from_name=name)
    sender = mailoutbox[0].message()["From"]
    assert sender.count("@") == 1
    assert "Bcc" not in mailoutbox[0].message()
    assert "=?utf-8?q?x" not in sender


@pytest.mark.parametrize("headers", [{"Bcc": "x@example.org"}, {"List-Unsubscribe": "<x>\r\nBcc: x@example.org"}])
def test_other_headers_are_refused(headers):
    with pytest.raises(ValueError):
        _queue(headers=headers)
    assert OutboundEmail.objects.count() == 0


def test_the_content_of_an_old_mail_is_erased_and_the_log_stays(mailoutbox):
    row = services.queue_email(
        "person@example.org",
        "notification_digest",
        {"charity_name": "River Aid", "bell_lines": ["1 unread"], "panel_link": "x", "settings_link": "x"},
    )
    call_command("prune_outbound_emails", verbosity=0)
    row.refresh_from_db()
    assert row.body_text
    with time_machine.travel(timezone.now() + timedelta(days=8), tick=False):
        call_command("prune_outbound_emails", verbosity=0)
    row.refresh_from_db()
    assert (row.body_text, row.body_html, row.context) == ("", "", {})
    assert (row.to_address, row.status) == ("person@example.org", "sent")


def test_the_development_server_prints_a_mail_as_text_with_whole_links():
    out = StringIO()
    link = "https://app.example.org/invite/" + "a1=" * 60
    message = EmailMultiAlternatives("Your invitation ✓", f"Open this link:\n{link}\n", to=["person@example.org"])
    message.attach_alternative(f"<p>{link}</p>", "text/html")
    assert ConsoleBackend(stream=out).send_messages([message]) == 1
    lines = out.getvalue().splitlines()
    assert link in lines and "Subject: Your invitation ✓" in lines
    assert "<p>" not in out.getvalue() and len(lines) < 12
