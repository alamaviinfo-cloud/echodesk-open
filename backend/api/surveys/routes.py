"""Staff API: surveys (builder, distribution, lifecycle), results, responses, exports; answering and field collection
(`/surveys/mine`, `/surveys/{id}/collect`, responses, the device queue's `/surveys/sync`, photos and signatures);
responses on a record (`/survey-responses`)."""

from datetime import date
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import JSONResponse

from api.dependencies import get_charity_from_path, get_current_user, require_membership, require_permission
from api.uploads import accept
from api.utils import content_disposition
from apps.uploads import pipeline

from . import collect, exports, responses, results, surveys
from .access import access_for
from .errors import SurveyError, error_response, run
from .schemas import (
    Channel,
    CollectSurvey,
    DefinitionIn,
    DevicePreference,
    MediaOut,
    MineOut,
    Purpose,
    RecordResponsePage,
    ResponseAck,
    ResponseDetail,
    ResponseIn,
    ResponseLinksIn,
    ResponsePage,
    ResultsOut,
    Status,
    SurveyCreate,
    SurveyListItem,
    SurveyOut,
    SurveyUpdate,
    SyncIn,
    SyncOut,
)
from .serialize import list_item, survey_out

router = APIRouter(prefix="/charities/{charity_id}", tags=["surveys"])

VIEW = Depends(require_permission("surveys.view"))
MANAGE = Depends(require_permission("surveys.manage"))
MEMBER = Depends(require_membership())
MEDIA_POLICY = pipeline.Policy(pipeline.IMAGES, 10 * 1024 * 1024, too_large=("error.surveys.file_too_large", 413))


async def _survey_out(charity, user, survey_or_error):
    if isinstance(survey_or_error, JSONResponse):
        return survey_or_error
    access = await access_for(user, charity)
    return await sync_to_async(survey_out)(survey_or_error, access)


def _filters(
    version: int | None = Query(None, ge=1),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    collector_id: UUID | None = Query(None),
    location: str | None = Query(None, max_length=120),
    channel: Channel | None = Query(None),
) -> dict:
    return {
        "version": version,
        "date_from": date_from,
        "date_to": date_to,
        "collector_id": collector_id,
        "location": location,
        "channel": channel,
    }


async def _with_survey(charity, survey_id, fn, *args):
    """Load the survey of this organization, then run `fn(charity, survey, *args)` (sync)."""

    def call():
        return fn(charity, surveys.get_survey(charity, survey_id), *args)

    return await run(call)


# ── answering and collecting (any active staff member; the survey decides who) ──


@router.get("/surveys/mine", response_model=MineOut, dependencies=[MEMBER])
async def my_surveys(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await run(collect.mine_sync, charity, user)


@router.put("/surveys/device", response_model=DevicePreference, dependencies=[MEMBER])
async def set_device(payload: DevicePreference, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """The person says whether the device they collect on is shared; it changes nobody else's setting."""
    return await sync_to_async(collect.set_shared_device_sync)(user, charity, payload.shared)


@router.post("/surveys/sync", response_model=SyncOut, dependencies=[MEMBER])
async def sync_responses(payload: SyncIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    items = [item.model_dump() for item in payload.responses]
    return await run(collect.sync_sync, charity, user, items)


# ── surveys ──


@router.get("/surveys", response_model=list[SurveyListItem], dependencies=[VIEW])
async def list_surveys(
    status_filter: Status | None = Query(None, alias="status"),
    purpose: Purpose | None = Query(None),
    q: str = Query("", max_length=100),
    charity=Depends(get_charity_from_path),
):
    rows = await sync_to_async(surveys.list_sync)(charity, status_filter, purpose, q)
    return [list_item(row) for row in rows]


@router.post("/surveys", response_model=SurveyOut, status_code=status.HTTP_201_CREATED, dependencies=[MANAGE])
async def create_survey(payload: SurveyCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    created = await run(surveys.create_sync, charity, user, payload.model_dump())
    if isinstance(created, JSONResponse):
        return created
    return await _survey_out(charity, user, await run(surveys.get_survey, charity, created.id))


@router.get("/surveys/{survey_id}", response_model=SurveyOut, dependencies=[VIEW])
async def get_survey(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _survey_out(charity, user, await run(surveys.get_survey, charity, survey_id))


@router.patch("/surveys/{survey_id}", response_model=SurveyOut, dependencies=[MANAGE])
async def update_survey(
    survey_id: UUID, payload: SurveyUpdate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    data = payload.model_dump(exclude_unset=True)
    return await _survey_out(charity, user, await run(surveys.update_sync, charity, user, survey_id, data))


@router.put("/surveys/{survey_id}/definition", response_model=SurveyOut, dependencies=[MANAGE])
async def save_definition(
    survey_id: UUID, payload: DefinitionIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    saved = await run(surveys.save_definition_sync, charity, user, survey_id, payload.model_dump())
    return await _survey_out(charity, user, saved if isinstance(saved, JSONResponse) else saved[0])


@router.post("/surveys/{survey_id}/open", response_model=SurveyOut, dependencies=[MANAGE])
async def open_survey(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _survey_out(charity, user, await run(surveys.open_sync, charity, survey_id))


@router.post("/surveys/{survey_id}/close", response_model=SurveyOut, dependencies=[MANAGE])
async def close_survey(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _survey_out(charity, user, await run(surveys.close_sync, charity, survey_id))


@router.post("/surveys/{survey_id}/regenerate-token", response_model=SurveyOut, dependencies=[MANAGE])
async def regenerate_token(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _survey_out(charity, user, await run(surveys.regenerate_token_sync, charity, survey_id))


@router.post(
    "/surveys/{survey_id}/duplicate",
    response_model=SurveyOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[MANAGE],
)
async def duplicate_survey(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await _survey_out(charity, user, await run(surveys.duplicate_sync, charity, user, survey_id))


@router.delete("/surveys/{survey_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[MANAGE])
async def delete_survey(survey_id: UUID, charity=Depends(get_charity_from_path)):
    outcome = await run(surveys.delete_sync, charity, survey_id)
    return outcome if isinstance(outcome, JSONResponse) else Response(status_code=status.HTTP_204_NO_CONTENT)


# ── results and responses ──


@router.get("/surveys/{survey_id}/results", response_model=ResultsOut, dependencies=[VIEW])
async def survey_results(
    survey_id: UUID,
    filters: dict = Depends(_filters),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    access = await access_for(user, charity)
    return await _with_survey(charity, survey_id, results.results_sync, access, filters)


@router.get("/surveys/{survey_id}/responses", response_model=ResponsePage, dependencies=[VIEW])
async def list_responses(
    survey_id: UUID,
    filters: dict = Depends(_filters),
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    access = await access_for(user, charity)
    return await _with_survey(charity, survey_id, results.responses_sync, access, filters, offset, limit)


@router.get("/surveys/{survey_id}/responses/{response_id}", response_model=ResponseDetail, dependencies=[VIEW])
async def get_response(
    survey_id: UUID, response_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    access = await access_for(user, charity)
    return await _with_survey(charity, survey_id, results.response_detail_sync, access, response_id)


@router.patch("/surveys/{survey_id}/responses/{response_id}", response_model=ResponseDetail, dependencies=[MANAGE])
async def relink_response(
    survey_id: UUID,
    response_id: UUID,
    payload: ResponseLinksIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    outcome = await _with_survey(
        charity, survey_id, responses.relink_sync, response_id, payload.model_dump(exclude_unset=True)
    )
    if isinstance(outcome, JSONResponse):
        return outcome
    access = await access_for(user, charity)
    return await _with_survey(charity, survey_id, results.response_detail_sync, access, response_id)


@router.delete(
    "/surveys/{survey_id}/responses/{response_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[MANAGE]
)
async def delete_response(survey_id: UUID, response_id: UUID, charity=Depends(get_charity_from_path)):
    outcome = await _with_survey(charity, survey_id, responses.delete_sync, response_id)
    return outcome if isinstance(outcome, JSONResponse) else Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/surveys/{survey_id}/export", dependencies=[MANAGE])
async def export_responses(
    survey_id: UUID,
    filters: dict = Depends(_filters),
    file_format: str = Query("xlsx", alias="format", pattern="^(csv|xlsx)$"),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    access = await access_for(user, charity)
    builder = exports.csv_bytes if file_format == "csv" else exports.xlsx_bytes

    def build(charity_, survey):
        return builder(charity_, survey, access, filters), exports.filename(survey, file_format)

    outcome = await _with_survey(charity, survey_id, build)
    if isinstance(outcome, JSONResponse):
        return outcome
    content, name = outcome
    media_type = (
        "text/csv; charset=utf-8"
        if file_format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(content=content, media_type=media_type, headers={"Content-Disposition": content_disposition(name)})


# ── answering one survey ──


@router.get("/surveys/{survey_id}/collect", response_model=CollectSurvey, dependencies=[MEMBER])
async def collect_survey(survey_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await run(collect.collect_detail_sync, charity, user, survey_id)


@router.post(
    "/surveys/{survey_id}/responses",
    response_model=ResponseAck,
    status_code=status.HTTP_201_CREATED,
    dependencies=[MEMBER],
)
async def submit_response(
    survey_id: UUID, payload: ResponseIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    ack = await run(collect.submit_sync, charity, user, survey_id, payload.model_dump())
    if isinstance(ack, dict) and ack["duplicate"]:
        return JSONResponse(
            status_code=200, content={**ack, "id": str(ack["id"]), "client_uuid": str(ack["client_uuid"])}
        )
    return ack


@router.post(
    "/surveys/{survey_id}/media", response_model=MediaOut, status_code=status.HTTP_201_CREATED, dependencies=[MEMBER]
)
async def upload_media(
    survey_id: UUID,
    file: UploadFile = File(...),
    client_media_id: str = Form(..., max_length=64),
    question_key: str = Form(..., max_length=40),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    allowed = await run(collect.media_allowed_sync, charity, user, survey_id)
    if isinstance(allowed, JSONResponse):
        return allowed
    # Then the bytes go through the pipeline (sniffed, scanned, re-encoded without EXIF/GPS).
    upload = await accept(file, MEDIA_POLICY, fallback_name="photo.jpg")
    try:
        media_key = UUID(client_media_id)
    except ValueError:
        return error_response(SurveyError("invalid_media_id", 400))
    outcome = await run(collect.store_media_sync, charity, user, survey_id, question_key, media_key, upload)
    if isinstance(outcome, JSONResponse):
        return outcome
    body, created = outcome
    if not created:
        return JSONResponse(status_code=200, content={key: str(value) for key, value in body.items()})
    return body


# ── responses on a record ──


@router.get("/survey-responses", response_model=RecordResponsePage, dependencies=[VIEW])
async def record_responses(
    beneficiary_id: UUID | None = Query(None),
    household_id: UUID | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    charity=Depends(get_charity_from_path),
):
    record = {"beneficiary_id": beneficiary_id, "household_id": household_id}
    return await run(results.record_responses_sync, charity, record, offset, limit)
