"""Browser sessions: refresh-token families, rotation with reuse detection, and the refresh cookie.

Every way in (password, 2FA, an invitation sign-up) opens a `RefreshTokenFamily` and answers
with a short access token in JSON and the refresh token in an HttpOnly cookie that only
`/api/v1/auth/*` ever receives (`deliver`). `POST /auth/token/refresh` rotates: the presented
generation must be the family's current one. An older generation means someone kept a copy, so the
family is revoked and the account signed out everywhere (`revoke_sessions` bumps `token_version`).

The browser attaches the cookie by itself, so a cookie refresh (and sign-out) must prove it comes
from the web app: `Origin` is one of the app origins and `X-Requested-With: echodesk` is set — a
header no form or same-site page can add without CORS letting it.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from asgiref.sync import sync_to_async
from django.utils import timezone as django_timezone
from fastapi import HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from apps.accounts.models import RefreshTokenFamily, User
from apps.accounts.services import revoke_sessions
from config import settings
from config.auth import DEV_APP_ORIGINS

from . import services

logger = logging.getLogger(__name__)

# The dispatcher mounts the API under /api/v1 (api/main.py); the cookie must reach only the auth routes.
COOKIE_PATH = "/api/v1/auth"
SECURE_COOKIE_NAME = "__Secure-rt"
PLAIN_COOKIE_NAME = "rt"
CLIENT_HEADER = "X-Requested-With"
CLIENT_HEADER_VALUE = "echodesk"

INVALID_REFRESH = "error.auth.invalid_refresh_token"
REFRESH_REUSED = "error.auth.refresh_token_reused"
ORIGIN_NOT_ALLOWED = "error.auth.origin_not_allowed"
CLIENT_HEADER_MISSING = "error.auth.client_header_missing"


class RefreshRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ── the cookie ──


def cookie_secure() -> bool:
    configured = settings.auth.refresh_cookie_secure
    return (not settings.debug) if configured is None else configured


def cookie_name() -> str:
    # `__Secure-` cookies without Secure are dropped by browsers, so plain-http development uses a plain name.
    return SECURE_COOKIE_NAME if cookie_secure() else PLAIN_COOKIE_NAME


def read_cookie(request: Request) -> str | None:
    return request.cookies.get(cookie_name()) or None


def set_refresh_cookie(response: Response, token: str, expires: datetime) -> None:
    # Host-only (no Domain): the API's own host, which the web app shares through the same-origin /api.
    response.set_cookie(
        cookie_name(),
        token,
        expires=expires,
        path=COOKIE_PATH,
        secure=cookie_secure(),
        httponly=True,
        samesite="strict",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(cookie_name(), path=COOKIE_PATH, secure=cookie_secure(), httponly=True, samesite="strict")


# ── who may use it ──


def _origin_of(url: str) -> str:
    parts = urlsplit(url.strip())
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def allowed_origins() -> frozenset[str]:
    configured = [_origin_of(origin) for origin in settings.auth.app_origins.split(",") if origin.strip()]
    origins = {origin for origin in configured if origin} or {_origin_of(settings.email.frontend_url)}
    if settings.debug:
        origins.update(DEV_APP_ORIGINS)
    origins.discard("")
    return frozenset(origins)


def ensure_from_web_app(request: Request) -> None:
    """403 unless the request comes from the web app's page (the CSRF guard of the cookie routes)."""
    origin = (request.headers.get("origin") or "").rstrip("/")
    if origin not in allowed_origins():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ORIGIN_NOT_ALLOWED)
    if request.headers.get(CLIENT_HEADER, "").strip().lower() != CLIENT_HEADER_VALUE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CLIENT_HEADER_MISSING)


# ── families ──


def _token_pair(user: User, family_id: uuid.UUID, generation: int) -> dict:
    access_token, access_expires = services.create_access_token(user, family_id)
    refresh_token, refresh_expires = services.create_refresh_token(user, family_id, generation)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "access_token_expires": access_expires,
        "refresh_token_expires": refresh_expires,
    }


def open_session_sync(user: User) -> dict:
    """Tokens for a new sign-in: a new family at generation 0."""
    family = RefreshTokenFamily(user=user, generation=0)
    tokens = _token_pair(user, family.id, family.generation)
    family.expires_at = tokens["refresh_token_expires"]
    family.save()
    return tokens


open_session = sync_to_async(open_session_sync)


def _user_for(payload) -> User | None:
    user = User.objects.filter(id=payload.sub, is_active=True).first()
    return user if user is not None and services.is_current(payload, user) else None


def _revoke_for_reuse(user: User, family: RefreshTokenFamily) -> None:
    logger.warning("Refresh token reuse: family %s of user %s revoked, all sessions ended", family.id, user.id)
    revoke_sessions(user, reason=RefreshTokenFamily.RevokedReason.REUSE)


def rotate_sync(token: str) -> dict:
    """The next token pair of the token's family; raises `RefreshRefused`."""
    payload = services.decode_refresh_token(token)
    user = _user_for(payload) if payload is not None else None
    if user is None:
        raise RefreshRefused(INVALID_REFRESH)
    family = RefreshTokenFamily.objects.filter(id=payload.fam, user=user).first()
    if family is None or family.revoked_at is not None:
        raise RefreshRefused(INVALID_REFRESH)
    if payload.gen == family.generation:
        tokens = _token_pair(user, family.id, payload.gen + 1)
        # Compare-and-set, so two refreshes racing with one token can't both win on any database.
        moved = RefreshTokenFamily.objects.filter(id=family.id, generation=payload.gen, revoked_at__isnull=True).update(
            generation=payload.gen + 1,
            rotated_at=django_timezone.now(),
            expires_at=tokens["refresh_token_expires"],
        )
        if moved:
            return tokens
        family.refresh_from_db()
        if family.revoked_at is not None:
            raise RefreshRefused(INVALID_REFRESH)
    # An older generation — or the same one used twice at once: a copy of the token is in someone's hands.
    _revoke_for_reuse(user, family)
    raise RefreshRefused(REFRESH_REUSED)


rotate = sync_to_async(rotate_sync)


def end_session_sync(token: str) -> None:
    """Sign-out of this browser: its family stops refreshing (other sessions stay signed in)."""
    payload = services.decode_refresh_token(token)
    if payload is None:
        return
    RefreshTokenFamily.objects.filter(id=payload.fam, user_id=payload.sub, revoked_at__isnull=True).update(
        revoked_at=django_timezone.now(), revoked_reason=RefreshTokenFamily.RevokedReason.LOGOUT
    )


end_session = sync_to_async(end_session_sync)


def prune_sync(older_than_days: int = 30) -> int:
    """Delete families whose last token ran out more than `older_than_days` ago (revoked or not)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    deleted, _ = RefreshTokenFamily.objects.filter(expires_at__lt=cutoff).delete()
    return deleted


# ── answers ──


def deliver(response: Response, tokens: dict) -> dict:
    """The JSON answer of a sign-in or refresh: the refresh token goes into the cookie, never into the body."""
    answer = dict(tokens)
    refresh_token = answer.pop("refresh_token", None)
    if refresh_token:  # none in a 2FA challenge: nothing is issued yet
        set_refresh_cookie(response, refresh_token, tokens["refresh_token_expires"])
    return answer


def refused(code: str, *, clear_cookie: bool) -> JSONResponse:
    response = JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": code}, headers={"WWW-Authenticate": "Bearer"}
    )
    if clear_cookie:
        clear_refresh_cookie(response)
    return response
