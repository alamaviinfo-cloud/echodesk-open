"""Queue, render and deliver e-mails.

    queue_email("alex@example.org", "password_reset", {"user_name": "Alex", "reset_url": url}, locale="en")

Templates live in `apps/mailer/templates/mailer/<key>.<locale>.subject.txt|.txt|.html` and extend
the shared `base.html` / `base.txt`. A mail is rendered once, stored as an `OutboundEmail` row and
handed to the mail threads after the surrounding transaction commits; `deliver_pending` (run every
minute by `send_pending_emails`) retries failures with a backoff, at most `MAX_ATTEMPTS` times.
"""

import logging
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from email.headerregistry import Address
from email.utils import parseaddr
from urllib.parse import urlencode

from django.core.mail import EmailMultiAlternatives
from django.db.models import F, Q
from django.template import TemplateDoesNotExist
from django.template.loader import select_template
from django.utils import timezone

from apps.mailer import attachments as mail_attachments
from apps.mailer.dispatch import deliver_after_commit
from apps.mailer.models import OutboundEmail
from config import settings

logger = logging.getLogger(__name__)

SUPPORTED_LOCALES = ("en", "tr")
# Locales only some templates have (automatic notifications). `normalize_locale` keeps answering en | tr for
# every other caller; `queue_email` sends a template in one of these when it has it, else in English.
PARTIAL_LOCALES = frozenset({"ar"})
DEFAULT_LOCALE = "en"
MAX_ATTEMPTS = 5
# Minutes to wait after the 1st, 2nd, 3rd and 4th failed attempt.
RETRY_BACKOFF_MINUTES = (1, 5, 30, 120)
# A sender that claimed a mail owns it this long, so the cron and the after-commit thread never both send it.
CLAIM_MINUTES = 10
# Context keys that may carry a credential (a link with a token, a code) are never stored.
_SECRET_KEY_PARTS = ("url", "link", "token", "password", "secret", "code")
# Templates whose body carries a sign-in or join link: the stored body is cleared once the mail is sent.
ONE_TIME_TEMPLATES = frozenset({"password_reset", "email_verification", "staff_invitation", "owner_invitation"})
_STORED_TEXT_LIMIT = 500


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    body_text: str
    body_html: str


def normalize_locale(locale: str | None) -> str:
    candidate = (locale or "").strip().lower()[:2]
    return candidate if candidate in SUPPORTED_LOCALES else DEFAULT_LOCALE


def frontend_link(path: str, **query) -> str:
    """An absolute link into the web app (EMAIL__FRONTEND_URL), for buttons in e-mails."""
    url = f"{settings.email.frontend_base}/{path.lstrip('/')}"
    return f"{url}?{urlencode(query)}" if query else url


def format_date(value: date | datetime, locale: str) -> str:
    if isinstance(value, datetime):
        value = timezone.localtime(value).date() if timezone.is_aware(value) else value.date()
    return value.strftime("%d.%m.%Y") if locale == "tr" else value.strftime("%d %b %Y")


def _template_locale(template_key: str, locale: str | None) -> str:
    candidate = (locale or "").strip().lower()[:2]
    if candidate not in PARTIAL_LOCALES:
        return normalize_locale(locale)
    try:
        select_template([f"mailer/{template_key}.{candidate}.txt"])
    except TemplateDoesNotExist:
        return "en"
    return candidate


def render_email(template_key: str, context: dict, locale: str = DEFAULT_LOCALE) -> RenderedEmail:
    locale = _template_locale(template_key, locale)
    full_context = {
        "brand_name": settings.brand_name,
        "frontend_url": settings.email.frontend_base,
        **context,
        "locale": locale,
    }

    def render(suffix: str) -> str:
        names = [f"mailer/{template_key}.{locale}.{suffix}", f"mailer/{template_key}.{DEFAULT_LOCALE}.{suffix}"]
        return select_template(names).render(full_context)

    subject = " ".join(render("subject.txt").split())
    return RenderedEmail(subject=subject[:255], body_text=render("txt").strip() + "\n", body_html=render("html"))


def _storable_context(context: dict) -> dict:
    stored = {}
    for key, value in context.items():
        if any(part in key.lower() for part in _SECRET_KEY_PARTS):
            continue
        if isinstance(value, str):
            stored[key] = value[:_STORED_TEXT_LIMIT]
        elif value is None or isinstance(value, (bool, int, float)):
            stored[key] = value
    return stored


# The From display name keeps letters of any script (with their combining marks), digits, spaces and these few
# marks. Everything else is dropped — quotes, <>, @, the "=?…?=" of an encoded word (a mail client decodes one
# into a second address), control and bidi-override characters.
SENDER_LABEL_MAX = 80
SENDER_LABEL_PUNCTUATION = frozenset(".,&'()-")


def _label_char_ok(char: str) -> bool:
    return char in SENDER_LABEL_PUNCTUATION or unicodedata.category(char)[0] in ("L", "M") or char.isdecimal()


def sender_label(name: str) -> str:
    """The safe form of a From display name ("" when nothing is left). The one choke point for every label: a
    staff-typed sender name, an organization's name, a stored row at send time."""
    words = ("".join(c for c in word if _label_char_ok(c)) for word in unicodedata.normalize("NFC", name or "").split())
    return " ".join(word for word in words if word)[:SENDER_LABEL_MAX].strip()


def is_safe_sender_label(name: str) -> bool:
    """True when `name` (spaces collapsed) comes through `sender_label` unchanged: nothing stripped, within the cap."""
    collapsed = " ".join(unicodedata.normalize("NFC", name or "").split())
    return sender_label(collapsed) == collapsed


# Extra headers a caller may add (`queue_email(headers=…)`): only these names, one-line values.
ALLOWED_HEADERS = frozenset({"List-Unsubscribe", "List-Unsubscribe-Post", "Auto-Submitted"})
_HEADER_VALUE_MAX = 2000


def clean_headers(headers) -> dict[str, str]:
    """The allow-listed extra headers; ValueError for another name or a value with CR/LF or a control character."""
    cleaned = {}
    for name, value in dict(headers or {}).items():
        if name not in ALLOWED_HEADERS:
            raise ValueError(f"header not allowed: {name!r}")
        if not isinstance(value, str) or not value or len(value) > _HEADER_VALUE_MAX:
            raise ValueError(f"bad value for header {name}")
        if any(unicodedata.category(char) == "Cc" for char in value):
            raise ValueError(f"header {name} has a line break or a control character")
        cleaned[name] = value
    return cleaned


def queue_email(
    to: str,
    template_key: str,
    context: dict,
    *,
    locale: str = DEFAULT_LOCALE,
    charity=None,
    attachments=None,
    reply_to: str = "",
    from_name: str = "",
    headers: dict | None = None,
) -> OutboundEmail:
    """Render and store one e-mail; it goes out after the current transaction commits.

    `attachments` are `apps.mailer.attachments.Attachment`s (allow-listed types, size-capped; ValueError otherwise);
    `reply_to` / `from_name` replace the platform's reply address and sender name for this mail only; `headers`
    adds `ALLOWED_HEADERS` (List-Unsubscribe…; ValueError for anything else)."""
    locale = _template_locale(template_key, locale)
    extra_headers = clean_headers(headers)
    rendered = render_email(template_key, context, locale)
    email = OutboundEmail.objects.create(
        to_address=to.strip(),
        subject=rendered.subject,
        template_key=template_key,
        locale=locale,
        context=_storable_context(context),
        body_text=rendered.body_text,
        body_html=rendered.body_html,
        charity=charity,
        attachments=mail_attachments.serialize(attachments),
        reply_to=(reply_to or "").strip(),
        from_name=sender_label(from_name),
        headers=extra_headers,
        next_attempt_at=timezone.now(),
    )
    deliver_after_commit(email.id)
    return email


# ── Delivery ──


def _due(now) -> Q:
    return Q(status__in=[OutboundEmail.Status.QUEUED, OutboundEmail.Status.FAILED], attempts__lt=MAX_ATTEMPTS) & (
        Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now)
    )


def _claim(email_id) -> OutboundEmail | None:
    """Take a due mail for this sender; None when it is not due or another sender got it first."""
    now = timezone.now()
    email = OutboundEmail.objects.filter(_due(now), pk=email_id).first()
    if email is None:
        return None
    claimed = OutboundEmail.objects.filter(pk=email.pk, status=email.status, attempts=email.attempts).update(
        attempts=F("attempts") + 1, next_attempt_at=now + timedelta(minutes=CLAIM_MINUTES)
    )
    if not claimed:
        return None
    email.attempts += 1
    return email


def _retry_at(attempts: int):
    if attempts >= MAX_ATTEMPTS:
        return None
    minutes = RETRY_BACKOFF_MINUTES[min(attempts, len(RETRY_BACKOFF_MINUTES)) - 1]
    return timezone.now() + timedelta(minutes=minutes)


def _from_header(from_name: str) -> str | None:
    """The platform's sender address under the mail's own display name; None = Django's DEFAULT_FROM_EMAIL."""
    from_name = sender_label(from_name)  # again at send time: a stored row is checked like a new one
    if not from_name:
        return None
    from django.conf import settings as django_settings

    _, address = parseaddr(django_settings.DEFAULT_FROM_EMAIL)
    # Django encodes a non-ASCII display name itself when it builds the header.
    return str(Address(display_name=from_name, addr_spec=address)) if address else None


def _stored_headers(email: OutboundEmail) -> dict[str, str]:
    try:
        return clean_headers(email.headers)
    except ValueError:
        # Checked when queued; a row changed by hand since goes without its extra headers rather than not at all.
        logger.warning("e-mail %s: stored extra headers refused, sending without them", email.pk)
        return {}


def _send(email: OutboundEmail) -> bool:
    message = EmailMultiAlternatives(
        subject=email.subject,
        body=email.body_text,
        to=[email.to_address],
        reply_to=[email.reply_to] if email.reply_to else [],
        from_email=_from_header(email.from_name),
        headers=_stored_headers(email),
    )
    if email.body_html:
        message.attach_alternative(email.body_html, "text/html")
    for entry in email.attachments or ():
        content = mail_attachments.content_of(entry)
        if content is not None:
            message.attach(entry.get("filename") or "attachment", content, entry.get("content_type"))
    try:
        message.send()
    except Exception as exc:
        # The mail id only: an address (or a server's error echoing it) never goes into the log.
        logger.warning("e-mail %s failed (attempt %s): %s", email.pk, email.attempts, type(exc).__name__)
        retry_at = _retry_at(email.attempts)
        failed = {
            "status": OutboundEmail.Status.FAILED,
            "last_error": f"{type(exc).__name__}: {exc}"[:1000],
            "next_attempt_at": retry_at,
        }
        if retry_at is None and email.attachments:
            # Given up for good: the files are never sent, so their content goes as after a successful send.
            failed["attachments"] = mail_attachments.without_content(email.attachments)
        OutboundEmail.objects.filter(pk=email.pk).update(**failed)
        return False
    sent = {"status": OutboundEmail.Status.SENT, "sent_at": timezone.now(), "last_error": "", "next_attempt_at": None}
    if email.template_key in ONE_TIME_TEMPLATES:
        # The link must not stay readable in the outbox.
        sent.update(body_text="", body_html="")
    if email.attachments:
        # The files went out; the log keeps only their names.
        sent["attachments"] = mail_attachments.without_content(email.attachments)
    OutboundEmail.objects.filter(pk=email.pk).update(**sent)
    return True


def deliver_one(email_id) -> str:
    """Send one queued/failed mail if it is due: 'sent', 'failed' or 'skipped'."""
    email = _claim(email_id)
    if email is None:
        return "skipped"
    return "sent" if _send(email) else "failed"


def deliver_pending(limit: int = 50) -> dict[str, int]:
    """Send the oldest due mails (queued ones the threads missed, failures whose backoff passed)."""
    due_ids = list(
        OutboundEmail.objects.filter(_due(timezone.now())).order_by("created_at").values_list("id", flat=True)[:limit]
    )
    counts = {"sent": 0, "failed": 0, "skipped": 0}
    for email_id in due_ids:
        counts[deliver_one(email_id)] += 1
    return counts
