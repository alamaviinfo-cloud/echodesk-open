"""Two-factor sign-in: the login step (`POST /auth/two-factor`) and the account's own 2FA settings.

A password sign-in of an account with 2FA answers `{two_factor_required, ticket}`
instead of tokens; the ticket is a 5-minute signed token naming the user and a fingerprint of
their password hash, so changing the password kills it. `POST /auth/two-factor {ticket, code}`
then issues the tokens.
"""

from asgiref.sync import sync_to_async
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils.crypto import constant_time_compare, salted_hmac
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from api.dependencies import get_current_user
from api.ratelimit import RateLimit, client_ip
from apps.accounts import two_factor
from apps.accounts.models import User

from . import sessions
from .schemas import (
    RecoveryCodesOut,
    Token,
    TwoFactorCodeIn,
    TwoFactorLogin,
    TwoFactorSetupIn,
    TwoFactorSetupOut,
    TwoFactorStatus,
)

router = APIRouter(prefix="/auth/two-factor", tags=["auth"])

TICKET_SALT = "auth.two-factor-ticket"
TICKET_MAX_AGE_SECONDS = 5 * 60
TICKET_INVALID = "error.auth.two_factor_ticket_invalid"
WRONG_PASSWORD = "error.auth.wrong_password"

LOGIN_PER_IP = RateLimit("auth-2fa-ip", limit=30, window_seconds=600)
# Six digits: a handful of guesses per ticket window, then the person waits.
LOGIN_PER_USER = RateLimit("auth-2fa-user", limit=8, window_seconds=600)
SETTINGS_PER_USER = RateLimit("auth-2fa-settings", limit=12, window_seconds=600)


def _fingerprint(user: User) -> str:
    return salted_hmac(TICKET_SALT, user.password).hexdigest()[:24]


def issue_ticket(user: User) -> str:
    return signing.TimestampSigner(salt=TICKET_SALT).sign_object({"u": str(user.id), "f": _fingerprint(user)})


def _user_for_ticket_sync(ticket: str) -> User | None:
    try:
        payload = signing.TimestampSigner(salt=TICKET_SALT).unsign_object(ticket, max_age=TICKET_MAX_AGE_SECONDS)
    except signing.BadSignature, ValueError, TypeError:
        return None
    if not isinstance(payload, dict):
        return None
    try:
        user = User.objects.filter(id=payload.get("u"), is_active=True).first()
    except ValidationError, ValueError, TypeError:  # malformed id
        return None
    if user is None or not constant_time_compare(str(payload.get("f")), _fingerprint(user)):
        return None
    return user


def sign_in_sync(user: User) -> dict:
    """Tokens, or the 2FA challenge when the account has an authenticator."""
    if two_factor.is_enabled(user):
        return {"two_factor_required": True, "ticket": issue_ticket(user)}
    return sessions.open_session_sync(user)


sign_in = sync_to_async(sign_in_sync)


def recommended_sync(user: User) -> bool:
    """Platform admins and organization owners are encouraged to use 2FA."""
    from apps.tenants.models import Membership

    if user.is_superuser:
        return True
    return Membership.objects.filter(user=user, is_owner=True, status=Membership.Status.ACTIVE).exists()


def _status_sync(user: User) -> dict:
    return {**two_factor.status(user), "recommended": recommended_sync(user)}


def _raise(err: two_factor.TwoFactorError):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err.code)


# ── sign-in step (public) ──


@router.post("", response_model=Token)
async def complete_sign_in(body: TwoFactorLogin, request: Request, response: Response):
    await LOGIN_PER_IP.enforce(client_ip(request))
    user = await sync_to_async(_user_for_ticket_sync)(body.ticket)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=TICKET_INVALID)
    await LOGIN_PER_USER.enforce(str(user.id))
    if not await sync_to_async(two_factor.verify)(user, body.code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=two_factor.INVALID_CODE)
    return sessions.deliver(response, await sessions.open_session(user))


# ── the signed-in person's own settings ──


@router.get("/status", response_model=TwoFactorStatus)
async def read_status(user: User = Depends(get_current_user)):
    return await sync_to_async(_status_sync)(user)


@router.post("/setup", response_model=TwoFactorSetupOut)
async def start_setup(body: TwoFactorSetupIn, user: User = Depends(get_current_user)):
    await SETTINGS_PER_USER.enforce(str(user.id))
    # Someone at an unlocked screen must not be able to bind their own phone to the account.
    if not await sync_to_async(user.check_password)(body.password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=WRONG_PASSWORD)
    try:
        secret, uri = await sync_to_async(two_factor.start_enrolment)(user)
    except two_factor.TwoFactorError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=err.code)
    return {"secret": secret, "otpauth_uri": uri}


@router.post("/confirm", response_model=RecoveryCodesOut)
async def confirm_setup(body: TwoFactorCodeIn, response: Response, user: User = Depends(get_current_user)):
    """Turns 2FA on. Every other session ends; `tokens` is this session's new pair."""
    await SETTINGS_PER_USER.enforce(str(user.id))
    try:
        codes = await sync_to_async(two_factor.confirm_enrolment)(user, body.code)
    except two_factor.TwoFactorError as err:
        _raise(err)
    tokens = sessions.deliver(response, await sessions.open_session(user))
    return {"recovery_codes": codes, "tokens": tokens}


@router.post("/disable", response_model=Token)
async def disable(body: TwoFactorCodeIn, response: Response, user: User = Depends(get_current_user)):
    """Turns 2FA off. Every other session ends; the answer is this session's new token pair."""
    await SETTINGS_PER_USER.enforce(str(user.id))
    try:
        await sync_to_async(two_factor.disable)(user, body.code)
    except two_factor.TwoFactorError as err:
        _raise(err)
    return sessions.deliver(response, await sessions.open_session(user))


@router.post("/recovery-codes", response_model=RecoveryCodesOut)
async def regenerate_recovery_codes(body: TwoFactorCodeIn, user: User = Depends(get_current_user)):
    await SETTINGS_PER_USER.enforce(str(user.id))
    try:
        codes = await sync_to_async(two_factor.regenerate_recovery_codes)(user, body.code)
    except two_factor.TwoFactorError as err:
        _raise(err)
    return {"recovery_codes": codes}
