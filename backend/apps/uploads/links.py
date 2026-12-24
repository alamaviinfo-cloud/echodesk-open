"""Per-viewer, short-lived links to private bytes.

A link names one object of one kind (`KINDS`) and one viewer, the person of the request that minted it
(`viewer_id`), and ends with the 15-minute window after the one it was minted in (the same viewer gets the same
URL inside a window, so browser caches work). `GET /api/v1/private-files/{token}` re-checks at every request that
the viewer may still see the object (the kind's resolver), then streams it with single-range `Range` support.

The route needs no login (links must work in `<a href>` / `<img src>`), so a link is a viewer-scoped capability:
whoever holds the URL gets the bytes with its viewer's live access, for 15 to 30 minutes. Treat it as a secret:
do not log, share or cache it beyond its window. The re-check bounds it (the viewer leaving or losing access ends
it at once); `core.log_formatting.LinkTokenRedactFilter` keeps it out of the access log.
"""

import importlib
import math
import re
import time
from dataclasses import dataclass

from django.core import signing

from apps.common.urls import build_api_url

LINK_SALT = "private-file-link"
WINDOW_SECONDS = 15 * 60
STREAM_CHUNK = 256 * 1024

# kind → "module:function" taking (object id, user) and answering a `Target` or None (gone / not allowed).
KINDS = {
    "file": "api.files.services:link_target",
    "task": "api.tasks.attachments:link_target",
    "volunteer_doc": "api.volunteers.files:document_target",
    "volunteer_cert": "api.volunteers.files:certification_target",
    "aid_signature": "api.beneficiaries.signatures:link_target",
    # Photo and signature answers of a survey.
    "survey_media": "api.surveys.media:link_target",
    "orphan_document": "api.orphans.documents:link_target",
    "orphan_media": "api.orphans.media:link_target",
    # The consent signature drawn on the phone.
    "assessment_signature": "api.assessments.signatures:link_target",
    # A draft's page and its preview, for the draft's uploader only.
    "photo_import_page": "api.photo_import.pages:page_target",
    "photo_import_preview": "api.photo_import.pages:preview_target",
}

# Rendered inline only when the browser cannot execute it; everything else downloads.
INLINE_SAFE = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf", "text/plain"})


class LinkInvalid(Exception):
    pass


@dataclass(frozen=True)
class Target:
    field: object  # a FieldFile on private storage
    name: str
    mime: str


def expires_at(now: float | None = None) -> int:
    now = time.time() if now is None else now
    return (math.floor(now / WINDOW_SECONDS) + 2) * WINDOW_SECONDS


def viewer_id():
    """The person a link may be minted for right now: the request's signed-in user, or None outside a request."""
    from apps.history import context

    return context.current().actor_id


def mint(kind: str, object_id, *, viewer=None, now: float | None = None) -> str:
    """The viewer's link to one object ("" when there is no viewer). Callers mint only for rows they already
    showed the viewer may see; the serving route checks again."""
    viewer = viewer if viewer is not None else viewer_id()
    if viewer is None or kind not in KINDS:
        return ""
    payload = {"k": kind, "o": str(object_id), "v": str(viewer), "e": expires_at(now)}
    return build_api_url(f"private-files/{signing.Signer(salt=LINK_SALT).sign_object(payload, compress=True)}")


def read_token(token: str) -> tuple[str, str, str]:
    """(kind, object id, viewer id) of a live link; LinkInvalid otherwise."""
    try:
        payload = signing.Signer(salt=LINK_SALT).unsign_object(token)
        kind, object_id, viewer, ends = payload["k"], payload["o"], payload["v"], int(payload["e"])
    except (signing.BadSignature, ValueError, KeyError, TypeError) as exc:
        raise LinkInvalid() from exc
    if ends < time.time() or kind not in KINDS:
        raise LinkInvalid()
    return kind, object_id, viewer


def _resolver(kind: str):
    module, function = KINDS[kind].split(":")
    return getattr(importlib.import_module(module), function)


def resolve(token: str) -> Target:
    """The object behind a live link whose viewer may still see it; LinkInvalid otherwise."""
    from apps.accounts.models import User

    kind, object_id, viewer = read_token(token)
    user = User.objects.filter(pk=viewer, is_active=True).first()
    target = _resolver(kind)(object_id, user) if user is not None else None
    if target is None:
        raise LinkInvalid()
    return target


# ── Range (single range; RFC 9110 lets a multi-range or malformed header get the whole file) ─────────────


@dataclass(frozen=True)
class ByteRange:
    start: int
    end: int  # inclusive

    @property
    def length(self) -> int:
        return self.end - self.start + 1


class RangeNotSatisfiable(Exception):
    def __init__(self, size: int = 0):
        super().__init__(size)
        self.size = size


_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
# Beyond any file we keep; also keeps `int()` away from thousands of digits (Python refuses > 4300 of them).
_HUGE = 10**18


def _number(digits: str) -> int:
    return int(digits) if len(digits) <= 18 else _HUGE


def parse_range(header: str | None, size: int) -> ByteRange | None:
    """One `bytes=a-b` / `a-` / `-n` range; None for no (or a multi-range) header — the whole file then."""
    if not header:
        return None
    match = _RANGE.match(header.strip())
    if not match:
        return None
    first, last = match.groups()
    if first == "" and last == "":
        return None
    if first == "":
        length = _number(last)
        if length == 0 or size == 0:
            raise RangeNotSatisfiable(size)
        return ByteRange(max(0, size - length), size - 1)
    start = _number(first)
    end = min(_number(last), size - 1) if last else size - 1
    if start >= size or end < start:
        raise RangeNotSatisfiable(size)
    return ByteRange(start, end)


def iter_range(source, start: int, length: int):
    """Yield `length` bytes of an open binary file from `start`, then close it."""
    try:
        source.seek(start)
        remaining = length
        while remaining > 0:
            chunk = source.read(min(STREAM_CHUNK, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        source.close()
