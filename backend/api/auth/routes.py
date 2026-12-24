from asgiref.sync import sync_to_async
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from api.dependencies import get_current_user
from api.ratelimit import client_ip
from apps.accounts import two_factor
from apps.accounts.models import User
from apps.accounts.services import revoke_sessions

from . import limits, recovery, services, sessions
from .schemas import (
    EmailVerificationConfirm,
    EmailVerificationOut,
    EmailVerificationRequest,
    MeOut,
    MeUpdate,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    Token,
    TwoFactorChallenge,
)
from .twofactor import recommended_sync, sign_in

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=Token | TwoFactorChallenge)
async def login_for_access_token(
    request: Request, response: Response, form_data: OAuth2PasswordRequestForm = Depends()
):
    """Tokens — or, for an account with 2FA, a ticket for `POST /auth/two-factor`."""
    email = services.normalize_email(form_data.username)  # username field carries email
    await limits.LOGIN_PER_IP.enforce(client_ip(request))
    await limits.LOGIN_PER_EMAIL.enforce(email)
    user = await services.authenticate_user(email, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="error.auth.invalid_credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return sessions.deliver(response, await sign_in(user))


@router.post("/token/refresh", response_model=Token)
async def refresh_token(request: Request, response: Response):
    """A new access token for the refresh cookie (rotated on every use; reusing an old one signs the
    account out everywhere). Requires the web app's Origin and `X-Requested-With`."""
    sessions.ensure_from_web_app(request)
    token = sessions.read_cookie(request)
    if not token:
        return sessions.refused(sessions.INVALID_REFRESH, clear_cookie=False)
    try:
        tokens = await sessions.rotate(token)
    except sessions.RefreshRefused as err:
        return sessions.refused(err.code, clear_cookie=True)
    return sessions.deliver(response, tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request):
    """Signs this browser out: its refresh family stops working and the cookie is cleared. Other
    sessions stay signed in (`/auth/change-password` and friends end those)."""
    sessions.ensure_from_web_app(request)
    token = sessions.read_cookie(request)
    if token:
        await sessions.end_session(token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    sessions.clear_refresh_cookie(response)
    return response


async def _me(user: User) -> MeOut:
    two_factor_enabled = await sync_to_async(two_factor.is_enabled)(user)
    return MeOut(
        id=str(user.id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        full_name=user.full_name,
        phone=user.phone,
        email_verified=user.email_verified,
        two_factor_enabled=two_factor_enabled,
        two_factor_recommended=not two_factor_enabled and await sync_to_async(recommended_sync)(user),
        is_superuser=user.is_superuser,
        locale=user.locale,
    )


@router.get("/me", response_model=MeOut)
async def read_me(user: User = Depends(get_current_user)):
    """The signed-in user's own profile (header avatar, account page)."""
    return await _me(user)


@router.patch("/me", response_model=MeOut)
async def update_me(body: MeUpdate, user: User = Depends(get_current_user)):
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(user, field, (value or "").strip())
    if changes:
        await user.asave(update_fields=list(changes))
    return await _me(user)


@router.post("/change-password", response_model=Token)
async def change_password(body: PasswordChange, response: Response, user: User = Depends(get_current_user)):
    """Sets the new password and signs the account out everywhere; this session gets a fresh token pair."""
    if not user.check_password(body.current_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="error.auth.wrong_password")
    try:
        validate_password(body.new_password, user)
    except ValidationError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="error.auth.weak_password")
    user.set_password(body.new_password)
    await user.asave(update_fields=["password"])
    await sync_to_async(revoke_sessions)(user)
    return sessions.deliver(response, await sessions.open_session(user))


# ── Password reset (public) ──


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
async def request_password_reset(body: PasswordResetRequest, request: Request):
    """Always 202: the answer never tells whether the address has an account."""
    email = services.normalize_email(body.email)
    await limits.RESET_REQUEST_PER_IP.enforce(client_ip(request))
    await limits.RESET_REQUEST_PER_EMAIL.enforce(email)
    if "@" in email:
        await recovery.request_password_reset(email, body.locale)
    return {"status": "accepted"}


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
async def confirm_password_reset(body: PasswordResetConfirm, request: Request):
    await limits.RESET_CONFIRM_PER_IP.enforce(client_ip(request))
    try:
        await recovery.confirm_password_reset(body.token, body.password)
    except recovery.RecoveryError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err.code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── E-mail verification ──


@router.post("/verify-email/request", status_code=status.HTTP_202_ACCEPTED)
async def request_email_verification(
    body: EmailVerificationRequest | None = None, user: User = Depends(get_current_user)
):
    if user.email_verified:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="error.auth.email_already_verified")
    await limits.VERIFY_REQUEST_PER_USER.enforce(str(user.id))
    await recovery.request_email_verification(user, body.locale if body else "")
    return {"status": "accepted"}


@router.post("/verify-email/confirm", response_model=EmailVerificationOut)
async def confirm_email_verification(body: EmailVerificationConfirm, request: Request):
    """Public: the link may be opened on a device where the person is not signed in."""
    await limits.VERIFY_CONFIRM_PER_IP.enforce(client_ip(request))
    try:
        await recovery.confirm_email_verification(body.token)
    except recovery.RecoveryError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err.code)
    return EmailVerificationOut(email_verified=True)
