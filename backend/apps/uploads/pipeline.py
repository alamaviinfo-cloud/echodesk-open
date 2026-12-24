"""The upload pipeline: every upload route passes through it before it looks at the bytes.

`check(data, name, policy)` runs, in order:
1. size: empty or over `policy.max_bytes` → the policy's own codes;
2. magic bytes: `sniff.sniff_file` against the route's allowlist (`policy.types`). The name and the browser's
   content type never let a type in; the stored content type is the sniffed one;
3. the virus scan of the original bytes, fail closed: infected → 422 `error.uploads.infected`; no scanner in
   production, or clamd down → 503 `error.uploads.scan_unavailable` (`scanner.scan_required`);
4. images (`sniff.IMAGE_TYPES`) are re-encoded (`images.reencode`: EXIF/GPS/XMP dropped, orientation applied,
   HEIC → JPEG, too many pixels refused → 415 `error.uploads.image_unreadable`) and the result is scanned too.

What comes back is the upload dict the services take (`filename`, `content_type`, `content`, `size`). Nothing here
stores bytes: routes store what `check` returns, never the request's file.
"""

import io
import logging
import os
from dataclasses import dataclass, replace

from . import clamd, images, sniff
from .conf import settings
from .scanner import get_scanner, scan_required

logger = logging.getLogger(__name__)

MB = 1024 * 1024

INFECTED = "error.uploads.infected"
SCAN_UNAVAILABLE = "error.uploads.scan_unavailable"
IMAGE_UNREADABLE = "error.uploads.image_unreadable"
FILE_TOO_LARGE = "error.uploads.file_too_large"
FILE_TYPE_NOT_ALLOWED = "error.uploads.file_type_not_allowed"
EMPTY_FILE = "error.uploads.empty_file"

# ── Allowlists (sniffed types) ──

IMAGES = sniff.IMAGE_TYPES
PDF = frozenset({"application/pdf"})
XML = frozenset({"application/xml"})
SVG = frozenset({"image/svg+xml"})
TEXT = frozenset({"text/plain", "text/csv"})
CSV = frozenset({"text/csv", "text/plain", "text/tab-separated-values"})
WORD = frozenset(
    {
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.oasis.opendocument.text",
    }
)
SHEETS = frozenset(
    {
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.oasis.opendocument.spreadsheet",
    }
)
XLSX = frozenset({"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})
SLIDES = frozenset(
    {
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.oasis.opendocument.presentation",
    }
)
OFFICE = WORD | SHEETS | SLIDES
DOCUMENTS = IMAGES | PDF | OFFICE | TEXT
# Voice recordings.
MEDIA = sniff.AUDIO_TYPES
_MARKUP = XML | SVG


class UploadRefused(Exception):
    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code, self.status = code, status


@dataclass(frozen=True)
class Policy:
    """One route's rules; `too_large`, `not_allowed` and `empty` are the (code, status) it answers."""

    types: frozenset
    max_bytes: int
    too_large: tuple[str, int] = (FILE_TOO_LARGE, 413)
    not_allowed: tuple[str, int] = (FILE_TYPE_NOT_ALLOWED, 415)
    empty: tuple[str, int] | None = None

    def but(self, **changes) -> "Policy":
        return replace(self, **changes)


def safe_name(name: str, fallback: str = "file") -> str:
    base = os.path.basename((name or "").replace("\\", "/")).strip().replace("\x00", "") or fallback
    stem, ext = os.path.splitext(base)
    return f"{stem[:120]}{ext[:12]}"


def _scan(data: bytes) -> None:
    scanner = get_scanner()
    if scanner is None:
        if scan_required():
            raise UploadRefused(SCAN_UNAVAILABLE, 503)
        logger.warning("upload not scanned: no UPLOADS__CLAMD_URL (development)")
        return
    try:
        verdict = scanner.scan(io.BytesIO(data))
    except clamd.Unavailable as exc:
        logger.warning("upload scan unavailable: %s", exc)
        raise UploadRefused(SCAN_UNAVAILABLE, 503) from None
    if verdict.infected:
        logger.warning("upload refused: %s", verdict.signature)
        raise UploadRefused(INFECTED, 422)


def _renamed(name: str, mime: str) -> str:
    if mime == "image/jpeg" and sniff.extension(name) in ("heic", "heif"):
        return name.rsplit(".", 1)[0] + ".jpg"
    return name


def check(data: bytes, name: str, policy: Policy) -> dict:
    """The bytes a route may store or process, or UploadRefused."""
    name = safe_name(name)
    if not data:
        raise UploadRefused(*(policy.empty or policy.not_allowed))
    if len(data) > policy.max_bytes:
        raise UploadRefused(*policy.too_large)
    found = sniff.sniff_file(io.BytesIO(data), name, markup=bool(policy.types & _MARKUP))
    if found is None or found.mime not in policy.types:
        raise UploadRefused(*policy.not_allowed)
    _scan(data)
    mime = found.mime
    if mime in sniff.IMAGE_TYPES:
        try:
            result = images.reencode(data, max_pixels=settings.max_image_pixels)
        except images.ImageRejected:
            raise UploadRefused(IMAGE_UNREADABLE, 415) from None
        _scan(result.data)
        data, mime, name = result.data, result.mime, _renamed(name, result.mime)
    return {"filename": name, "content_type": mime, "content": data, "size": len(data)}
