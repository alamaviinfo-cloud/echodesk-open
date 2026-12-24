"""Public (no-login) application endpoints: the form, the submission, the status check.

Abuse protection without a third-party captcha: a honeypot field (`website`) that
people never see, a signed form ticket that must be a few seconds old, cache-based
rate limits per IP + form, per IP and per form, and size limits on the body,
fields and files. The applicant always gets the same "received" answer, whether a
new record was created or an existing one matched.
"""

import json

from asgiref.sync import sync_to_async
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException

from api.applications import public, security, uploads
from api.applications.answers import AnswerError
from api.ratelimit import RateLimit, client_ip

from .schemas import PublicFormOut, PublicStatusOut, PublicSubmitResult

public_router = APIRouter(prefix="/public", tags=["applications-public"])

FORM_READS = RateLimit("apply-form-read", limit=60, window_seconds=60)
SUBMITS_PER_IP_AND_FORM = RateLimit("apply-submit-ip-form", limit=5, window_seconds=600)
SUBMITS_PER_IP = RateLimit("apply-submit-ip", limit=20, window_seconds=3600)
SUBMITS_PER_FORM = RateLimit("apply-submit-form", limit=300, window_seconds=3600)
STATUS_PER_IP = RateLimit("apply-status-ip", limit=10, window_seconds=600)
STATUS_PER_CODE = RateLimit("apply-status-code", limit=5, window_seconds=600)

MAX_BODY_BYTES = uploads.MAX_FILES * uploads.MAX_FILE_BYTES + 1024 * 1024
MAX_PAYLOAD_BYTES = 128 * 1024


def _answer_error(exc: AnswerError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.code, "field_id": exc.field_id})


@public_router.get("/forms/{token}", response_model=PublicFormOut)
async def public_form(token: str, request: Request, lang: str | None = Query(None, max_length=8)):
    """The form in `lang` (tr / en / ar) when it has that language, else its own."""
    await FORM_READS.enforce(client_ip(request))
    return await sync_to_async(lambda: public.public_form_out(public.open_form_sync(token), lang))()


async def _read_body(request: Request):
    if int(request.headers.get("content-length") or 0) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="error.applications.payload_too_large")
    try:
        form_data = await request.form(max_files=uploads.MAX_FILES, max_fields=10, max_part_size=MAX_PAYLOAD_BYTES)
    except MultiPartException as exc:
        raise HTTPException(status_code=400, detail="error.applications.invalid_payload") from exc
    try:
        payload = json.loads(str(form_data.get("payload") or "{}"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="error.applications.invalid_payload") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("answers", {}), dict):
        raise HTTPException(status_code=400, detail="error.applications.invalid_payload")
    parts = [
        (key, value)
        for key, value in form_data.multi_items()
        if key.startswith(uploads.FILE_PART_PREFIX) and isinstance(value, UploadFile)
    ]
    return payload, parts


@public_router.post("/forms/{token}/submit", response_model=PublicSubmitResult, status_code=status.HTTP_201_CREATED)
async def submit_application(token: str, request: Request):
    ip = client_ip(request)
    await SUBMITS_PER_IP_AND_FORM.enforce(ip, token)
    await SUBMITS_PER_IP.enforce(ip)
    await SUBMITS_PER_FORM.enforce(token)
    form = await sync_to_async(public.open_form_sync)(token)
    payload, parts = await _read_body(request)
    if str(payload.get("website") or "").strip():
        # Honeypot filled: a bot. Answer like a success and store nothing.
        thanks = public.form_text(
            form, "thank_you_text", public.form_language(form, str(payload.get("language") or ""))
        )
        return {"reference_code": security.new_reference_code(), "thank_you_text": thanks, "status_contact": ""}
    file_field_ids = {str(f.id) for f in form.fields.all() if f.field_type == "file"}
    try:
        upload_list = await uploads.read_uploads(parts, file_field_ids)
        submission = public.Submission(
            answers=payload.get("answers") or {},
            consent=payload.get("consent") is True,
            ticket=str(payload.get("ticket") or ""),
            uploads=upload_list,
            ip=ip,
            user_agent=request.headers.get("user-agent", ""),
            language=str(payload.get("language") or "")[:8],
        )
        return await sync_to_async(public.submit_sync)(token, submission)
    except AnswerError as exc:
        return _answer_error(exc)


class StatusIn(BaseModel):
    code: str = Field(..., min_length=4, max_length=20)
    phone: str = Field("", max_length=40)
    email: str = Field("", max_length=254)


# POST, not GET: the phone number / e-mail must not end up in URLs, access logs or browser history.
@public_router.post("/applications/status", response_model=PublicStatusOut)
async def application_status(payload: StatusIn, request: Request):
    if not payload.phone.strip() and not payload.email.strip():
        raise HTTPException(status_code=400, detail="error.applications.contact_required")
    await STATUS_PER_IP.enforce(client_ip(request))
    await STATUS_PER_CODE.enforce(security.normalize_reference_code(payload.code) or payload.code.upper())
    result = await sync_to_async(public.status_sync)(payload.code, payload.phone.strip(), payload.email)
    if result is None:
        raise HTTPException(status_code=404, detail="error.applications.status_not_found")
    return result
