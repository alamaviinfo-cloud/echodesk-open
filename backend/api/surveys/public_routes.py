"""Public (no-login) survey endpoints: the survey and a response.

Abuse protection like the application forms, without a third-party captcha: a honeypot field (`website`), a
signed ticket that must be a few seconds old, cache-based rate limits per IP + survey, per IP and per survey, and
a size limit on the body. Photo and signature questions are never on a public survey.
"""

from fastapi import APIRouter, HTTPException, Request, status

from api.ratelimit import RateLimit, client_ip

from . import public
from .errors import run
from .schemas import PublicResponseIn, PublicResponseOut, PublicSurveyOut

public_router = APIRouter(prefix="/public/surveys", tags=["surveys-public"])

READS = RateLimit("survey-read", limit=60, window_seconds=60)
SUBMITS_PER_IP_AND_SURVEY = RateLimit("survey-submit-ip-survey", limit=10, window_seconds=600)
SUBMITS_PER_IP = RateLimit("survey-submit-ip", limit=30, window_seconds=3600)
SUBMITS_PER_SURVEY = RateLimit("survey-submit-survey", limit=1000, window_seconds=3600)
MAX_BODY_BYTES = 128 * 1024


@public_router.get("/{token}", response_model=PublicSurveyOut)
async def public_survey(token: str, request: Request):
    await READS.enforce(client_ip(request))
    return await run(public.public_survey_sync, token)


@public_router.post("/{token}/responses", response_model=PublicResponseOut, status_code=status.HTTP_201_CREATED)
async def public_response(token: str, payload: PublicResponseIn, request: Request):
    if int(request.headers.get("content-length") or 0) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="error.surveys.payload_too_large")
    ip = client_ip(request)
    await SUBMITS_PER_IP_AND_SURVEY.enforce(ip, token)
    await SUBMITS_PER_IP.enforce(ip)
    await SUBMITS_PER_SURVEY.enforce(token)
    if payload.website.strip():
        # Honeypot filled: a bot. Answer like a success and store nothing.
        return {"thank_you": {}}
    submission = public.PublicSubmission(
        version_id=payload.version_id,
        language=payload.language,
        answers=payload.answers,
        consent=payload.consent,
        ticket=payload.ticket,
        respondent_key=payload.respondent_key,
        client_uuid=payload.client_uuid,
        ip=ip,
        user_agent=request.headers.get("user-agent", ""),
    )
    return await run(public.submit_sync, token, submission)
