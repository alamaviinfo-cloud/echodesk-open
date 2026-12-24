"""Pages of a draft: from an upload (already through `apps.uploads.pipeline.check`) to the image the model reads.

- A photo (re-encoded by the pipeline: no EXIF, no GPS, HEIC as JPEG) is downscaled to the largest size the model reads
  without resizing it again (Claude 4.7 and later: ≤ 2576 px on the long edge and ≤ 4784 visual tokens of
  28 × 28 px), so the boxes the model gives are pixels of exactly the stored page.
- A scanned PDF is rasterized page by page here (the provider rasterizes PDFs at sizes we do not control, so boxes
  could not be mapped back) and the PDF itself is not kept.
- What is stored is what was sent (JPEG) plus a 400 px WebP preview; the SHA-256 of the sent bytes goes to the access
  log. Nothing here keeps a file name.

The per-viewer link resolvers at the end (`apps.uploads.links` kinds `photo_import_page` / `photo_import_preview`)
serve a page only to its draft's uploader, while they still may use the draft's mode in that organization; an
approved draft's source scans only while they hold the mode's narrowest sight (`Caller.sees_sources`).
"""

import hashlib
import io
import math
import mimetypes
from dataclasses import dataclass

from apps.uploads import images
from apps.uploads.conf import settings as upload_settings

MAX_EDGE = 2576
MAX_VISUAL_TOKENS = 4784
TILE = 28
JPEG_QUALITY = 85
PREVIEW_WIDTH = 400
# A PDF page is rendered at most this sharp before it is fitted to the model's limits.
MAX_PDF_SCALE = 4.0
PDF_UNREADABLE = "error.photo_import.pdf_unreadable"


class PageRefused(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


@dataclass(frozen=True)
class PreparedPage:
    data: bytes
    width: int
    height: int
    preview: bytes
    sha256: str


def resized_size(width: int, height: int, max_edge: int = MAX_EDGE, max_tokens: int = MAX_VISUAL_TOKENS):
    """The size the model reads an image at (the formula of Anthropic's vision documentation): the largest
    aspect-preserving size within both limits. Python's round() sends halves to the even neighbour, as the API does."""

    def fits(w, h):
        return (
            math.ceil(w / TILE) * TILE <= max_edge
            and math.ceil(h / TILE) * TILE <= max_edge
            and math.ceil(w / TILE) * math.ceil(h / TILE) <= max_tokens
        )

    if fits(width, height):
        return width, height
    if height > width:
        h, w = resized_size(height, width, max_edge, max_tokens)
        return w, h
    aspect = width / height
    lo, hi = 1, width
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def _fit(image) -> PreparedPage:
    from PIL import Image

    image = image.convert("RGB")
    width, height = resized_size(*image.size)
    if (width, height) != image.size:
        image = image.resize((width, height), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    data = buffer.getvalue()
    preview = images.thumbnail(data, "image/jpeg", max_pixels=upload_settings.max_image_pixels, width=PREVIEW_WIDTH)
    return PreparedPage(data, width, height, preview, hashlib.sha256(data).hexdigest())


def from_image(data: bytes) -> PreparedPage:
    """A photo the pipeline already re-encoded (its pixel count checked there)."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            return _fit(image)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise PageRefused("error.uploads.image_unreadable", 415) from exc


def pdf_page_count(data: bytes) -> int:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:  # pdfium raises its own error types for broken or encrypted files
        raise PageRefused(PDF_UNREADABLE) from exc
    try:
        return len(pdf)
    finally:
        pdf.close()


def from_pdf(data: bytes, max_pages: int) -> list[PreparedPage]:
    """Every page of a scanned PDF as a fitted image; more than `max_pages` pages is refused before rendering."""
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        raise PageRefused(PDF_UNREADABLE) from exc
    try:
        if len(pdf) == 0:
            raise PageRefused(PDF_UNREADABLE)
        if len(pdf) > max_pages:
            raise PageRefused("error.photo_import.too_many_pages", 413)
        out = []
        for index in range(len(pdf)):
            page = pdf[index]
            width, height = page.get_size()
            if width <= 0 or height <= 0:
                raise PageRefused(PDF_UNREADABLE)
            scale = min(MAX_PDF_SCALE, MAX_EDGE / max(width, height))
            out.append(_fit(page.render(scale=scale).to_pil()))
        return out
    except PageRefused:
        raise
    except Exception as exc:
        raise PageRefused(PDF_UNREADABLE) from exc
    finally:
        pdf.close()


def prepare(upload: dict, max_pages: int) -> list[PreparedPage]:
    """The pages of one checked upload (`pipeline.check`'s dict)."""
    if upload["content_type"] == "application/pdf":
        return from_pdf(upload["content"], max_pages)
    return [from_image(upload["content"])]


# ── per-viewer links ──


def _page_for(page_id, user):
    from apps.photo_import.models import PhotoImportPage

    from .access import Caller, staff_permissions

    page = PhotoImportPage.objects.filter(id=page_id).select_related("draft__charity").first()
    if page is None or user is None or page.draft.created_by_id != user.pk:
        return None
    draft = page.draft
    from apps.modules.gate import module_enabled_sync

    if not module_enabled_sync(draft.charity_id, "orphans"):
        return None
    permissions = staff_permissions(user, draft.charity)
    if permissions is None:
        return None
    caller = Caller(user, draft.charity, permissions)
    if not caller.may(draft.mode):
        return None
    from apps.photo_import.models import DraftStatus

    if draft.status == DraftStatus.APPROVED and not caller.sees_sources(draft.mode):
        return None
    from apps.orphans import stepup as section

    if not section.links_open(user.pk, draft.charity_id):
        return None  # the section lock: no sign-in of the person is unlocked
    return page


def _target(field, number: int, suffix: str):
    from apps.uploads.links import Target

    name = f"page-{number}.{suffix}"
    return Target(field=field, name=name, mime=mimetypes.guess_type(name)[0] or "")


def page_target(page_id, user):
    page = _page_for(page_id, user)
    return None if page is None or not page.file else _target(page.file, page.number, "jpg")


def preview_target(page_id, user):
    page = _page_for(page_id, user)
    return None if page is None or not page.preview else _target(page.preview, page.number, "webp")
