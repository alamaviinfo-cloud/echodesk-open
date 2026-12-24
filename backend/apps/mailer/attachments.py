"""Files sent with an e-mail (an .ics, an image): small, from an allow-list, stored on the row until sent.

    queue_email(to, key, context, attachments=[Attachment("calendar.ics", "text/calendar", ics_text)])

An `Attachment` holds text (stored as is) or bytes (stored as base64) in `OutboundEmail.attachments`, so a retry
sends exactly what was queued. Once the mail went out the content is dropped and only the name, type and size stay.
Anything outside the caps raises `ValueError` at queue time, never at send time.
"""

import base64
import re
import unicodedata
from dataclasses import dataclass

# What a mail may carry: calendar files, images, PDFs and plain text, never anything a mail client would run.
ALLOWED_CONTENT_TYPES = frozenset(
    {"text/calendar", "text/plain", "text/csv", "image/png", "image/jpeg", "image/gif", "application/pdf"}
)
MAX_ATTACHMENTS = 5
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_FILENAME = 100
_UNSAFE_FILENAME = re.compile(r"[^\w.\- ()]+", re.UNICODE)


@dataclass(frozen=True)
class Attachment:
    filename: str
    content_type: str
    # str for text files (an .ics), bytes for binary ones (a PNG).
    content: str | bytes


def _safe_filename(name: str) -> str:
    """A plain file name: no path, no control characters, no header-breaking characters."""
    name = unicodedata.normalize("NFC", (name or "").replace("\\", "/").rsplit("/", 1)[-1])
    name = _UNSAFE_FILENAME.sub("_", name).strip(" ._")
    return name[:MAX_FILENAME] or "attachment"


def serialize(attachments) -> list[dict]:
    """The rows' JSON for `attachments`; raises ValueError when a file breaks a rule."""
    attachments = list(attachments or ())
    if len(attachments) > MAX_ATTACHMENTS:
        raise ValueError("too many attachments")
    stored, total = [], 0
    for attachment in attachments:
        content_type = (attachment.content_type or "").split(";", 1)[0].strip().lower()
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError(f"attachment type not allowed: {content_type!r}")
        entry = {"filename": _safe_filename(attachment.filename), "content_type": content_type}
        if isinstance(attachment.content, bytes):
            size = len(attachment.content)
            entry["base64"] = base64.b64encode(attachment.content).decode("ascii")
        elif isinstance(attachment.content, str):
            size = len(attachment.content.encode("utf-8"))
            entry["text"] = attachment.content
        else:
            raise ValueError("attachment content must be str or bytes")
        total += size
        entry["size"] = size
        stored.append(entry)
    if total > MAX_TOTAL_BYTES:
        raise ValueError("attachments too large")
    return stored


def content_of(entry: dict) -> str | bytes | None:
    """A stored attachment's content, or None once it was dropped after sending."""
    if "text" in entry:
        return entry["text"]
    if "base64" in entry:
        return base64.b64decode(entry["base64"])
    return None


def without_content(entries: list[dict]) -> list[dict]:
    """What the delivery log keeps after sending: name, type and size."""
    return [
        {"filename": e.get("filename", ""), "content_type": e.get("content_type", ""), "size": e.get("size", 0)}
        for e in entries or ()
    ]
