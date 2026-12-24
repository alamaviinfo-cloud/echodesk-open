"""What one notification says: the rule's text in the person's language, filled at send time — or with samples.

The preview and "send to me" use `compose_sample` (placeholder samples and the record kind's sample detail lines),
never a real person's data.
"""

from dataclasses import dataclass, field

from apps.autonotify import texts
from apps.autonotify.contracts import LOCALES, TRANSACTIONAL, Attachment, Recipient, RecordKind, Template
from apps.autonotify.rules import Effective

TEMPLATE_KEY = "autonotify"


@dataclass(frozen=True)
class Button:
    label: str
    url: str
    primary: bool


@dataclass
class Composition:
    locale: str
    subject: str
    body: str
    details: list[tuple[str, str]] = field(default_factory=list)
    buttons: list[Button] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)


def locale_for(charity, recipient: Recipient | None = None) -> str:
    for candidate in ((recipient.locale if recipient else ""), getattr(charity, "default_locale", "")):
        code = (candidate or "").strip().lower()[:2]
        if code in LOCALES:
            return code
    return "en"


def _fill(template: Template, values: dict) -> tuple[str, str]:
    return (
        texts.fill(template.subject, values, single_line=True),
        texts.fill(template.body, values),
    )


def _buttons(effective: Effective, urls: dict, locale: str) -> list[Button]:
    buttons = []
    for button in effective.spec.links:
        url = urls.get(button.key)
        if url:
            label = button.label.get(locale) or button.label.get("en") or button.label.get("tr", "")
            buttons.append(Button(label=label, url=url, primary=button.primary))
    return buttons


def compose(charity, effective: Effective, kind: RecordKind, record, recipient: Recipient, locale: str) -> Composition:
    values = {
        "organization": charity.name,
        "first_name": texts.first_name(recipient.name),
        "full_name": recipient.name or "",
        **dict(kind.values(record, locale) if kind.values else {}),
        **dict(recipient.values or {}),
    }
    subject, body = _fill(effective.templates[locale], values)
    spec = effective.spec
    details = list(kind.details(record, locale)) if spec.details and kind.details else []
    urls = dict(kind.links(record, recipient, locale)) if kind.links and spec.links else {}
    attachments = list(spec.attachments(record, recipient, locale)) if spec.attachments else []
    return Composition(
        locale=locale,
        subject=subject,
        body=body,
        details=[(str(label), str(value)) for label, value in details],
        buttons=_buttons(effective, urls, locale),
        attachments=attachments,
    )


def compose_sample(charity, effective: Effective, kind: RecordKind, placeholders, locale: str) -> Composition:
    """The rule's (or a draft's) text with sample values; links point at the web app's start page."""
    from apps.mailer.services import frontend_link

    values = {placeholder.key: texts.sample_of(placeholder, locale) for placeholder in placeholders}
    values["organization"] = charity.name
    subject, body = _fill(effective.templates[locale], values)
    details = list(kind.sample_details(locale)) if effective.spec.details and kind.sample_details else []
    sample_urls = {button.key: frontend_link("") for button in effective.spec.links}
    return Composition(
        locale=locale,
        subject=subject,
        body=body,
        details=[(str(label), str(value)) for label, value in details],
        buttons=_buttons(effective, sample_urls, locale),
    )


def email_context(
    charity,
    effective: Effective,
    composition: Composition,
    *,
    unsubscribe_url: str = "",
    replyable: bool = False,
    test: bool = False,
) -> dict:
    primary = next((b for b in composition.buttons if b.primary), None)
    secondary = next((b for b in composition.buttons if not b.primary), None)
    return {
        "org_name": charity.name,
        "title": composition.subject,
        "paragraphs": texts.paragraphs(composition.body),
        "details": [{"label": label, "value": value} for label, value in composition.details],
        "button_label": primary.label if primary else "",
        "button_url": primary.url if primary else "",
        "secondary_label": secondary.label if secondary else "",
        "secondary_url": secondary.url if secondary else "",
        "transactional": effective.spec.category == TRANSACTIONAL,
        "unsubscribe_url": unsubscribe_url,
        "replyable": replyable,
        "test": test,
        "rule_key": effective.spec.key,
    }
