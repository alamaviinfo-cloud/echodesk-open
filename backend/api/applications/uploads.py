"""Documents applicants attach (ID copies, reports, photos of papers).

Type is decided from the file's first bytes, never from the name or the browser's
content type. Files are stored as `CharityFile`s on the volunteer/beneficiary record, on
the private storage; a question marked sensitive (and every beneficiary document) gets
`is_sensitive`, so only `files.view_sensitive` sees it in Files.
"""

import os
from dataclasses import dataclass

from fastapi import HTTPException, UploadFile

from api.applications.answers import AnswerError
from api.files import services as file_services
from apps.uploads import pipeline, sniff

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES = 5
ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif", "application/pdf"]
# The shared pipeline: sniffed type, ClamAV, images re-encoded without EXIF/GPS (HEIC arrives as JPEG).
UPLOAD_POLICY = pipeline.Policy(
    frozenset(ACCEPTED_TYPES),
    MAX_FILE_BYTES,
    too_large=("error.applications.file_too_large", 400),
    not_allowed=("error.applications.file_type", 400),
)
FILE_PART_PREFIX = "file_"


@dataclass
class Upload:
    field_id: str
    filename: str
    content: bytes
    mime_type: str


def sniff_type(content: bytes) -> str | None:
    found = sniff.sniff_head(content[: sniff.HEAD_BYTES], "")
    return found.mime if found is not None and found.mime in ACCEPTED_TYPES else None


def _safe_name(filename: str) -> str:
    name = os.path.basename((filename or "").replace("\\", "/")).strip() or "document"
    stem, ext = os.path.splitext(name)
    return f"{stem[:80]}{ext[:10]}"


async def _accept(content: bytes, filename: str, field_id: str) -> dict:
    """The policy's own refusals name the question; a virus or a scanner outage answers as itself."""
    import asyncio

    try:
        return await asyncio.to_thread(pipeline.check, content, filename, UPLOAD_POLICY.but(max_bytes=MAX_FILE_BYTES))
    except pipeline.UploadRefused as refused:
        if refused.code in (UPLOAD_POLICY.too_large[0], UPLOAD_POLICY.not_allowed[0]):
            raise AnswerError(refused.code, field_id) from None
        raise HTTPException(status_code=refused.status, detail=refused.code) from None


async def read_uploads(parts: list[tuple[str, UploadFile]], file_field_ids: set[str]) -> list[Upload]:
    """Read `file_<field id>` parts; refuses unknown questions, too many/too big/unsupported files."""
    uploads: list[Upload] = []
    for part_name, upload in parts:
        field_id = part_name.removeprefix(FILE_PART_PREFIX)
        if field_id not in file_field_ids:
            raise AnswerError("error.applications.invalid_answer", field_id)
        if len(uploads) >= MAX_FILES:
            raise AnswerError("error.applications.too_many_files", field_id)
        content = await upload.read(MAX_FILE_BYTES + 1)
        if not content:
            continue
        accepted = await _accept(content, upload.filename or "", field_id)
        uploads.append(
            Upload(field_id, _safe_name(accepted["filename"]), accepted["content"], accepted["content_type"])
        )
    return uploads


def store(charity, upload: Upload, *, sensitive: bool, note: str, volunteer_id=None, beneficiary_id=None):
    meta = {
        "name": upload.filename,
        "tags": ["application"],
        "note": note,
        "is_sensitive": sensitive,
        "volunteer_id": volunteer_id,
        "beneficiary_id": beneficiary_id,
    }
    payload = {"filename": upload.filename, "content_type": upload.mime_type, "content": upload.content}
    return file_services.store_module_file(charity, None, payload, meta)
